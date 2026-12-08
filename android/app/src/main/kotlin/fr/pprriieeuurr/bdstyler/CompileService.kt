package fr.pprriieeuurr.bdstyler

import android.Manifest.permission.POST_NOTIFICATIONS
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager.PERMISSION_GRANTED
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.util.Log
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.concurrent.thread
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.json.JSONObject

private const val TAG = "BDStyler"
private const val CHANNEL = "compilation"
private const val ONGOING = 1
private const val FINISHED = 2

/** A disc being compiled, or the last one compiled: what the screen and the notification show. */
sealed interface Compilation {
    data object Idle : Compilation

    /** `phase`: "compile" or "check"; `message`: what the core says of it; `done`: the share of
     * the whole work, from 0 to 1; `stopping`: the user asked to stop. */
    data class Running(
        val start: Long,
        val name: String,
        val phase: String = "compile",
        val message: String = "",
        val done: Double = 0.0,
        val stopping: Boolean = false,
    ) : Compilation

    /** What `bridge.compile_disc()` or `bridge.compile_project()` answers, or the error that
     * stopped it. */
    data class Done(val name: String, val result: Result<JSONObject>, val elapsedMs: Long) :
        Compilation

    companion object {
        private val current = MutableStateFlow<Compilation>(Idle)
        val state: StateFlow<Compilation> = current

        internal fun set(value: Compilation) {
            current.value = value
        }
    }
}

/**
 * Compiles a disc prepared by `bridge.plan_disc()` or a project of the editor, in the foreground:
 * the encoding lasts as long as the videos, often more, and Android would stop an application in
 * the background. A partial
 * wake lock keeps the processor going while the screen is off; the notification shows the
 * progress and can stop the compilation.
 *
 * The requests (a disc, stop) and the end of a compilation are handled on the main thread, one
 * after the other: a disc asked for just as the previous one ends is not lost.
 */
class CompileService : Service() {
    private val stop = AtomicBoolean(false)
    private val main = Handler(Looper.getMainLooper())
    private var worker: Thread? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private var lastStartId = 0
    private var shown = -1 // the per mille last shown in the notification
    private var shownAt = 0L

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        val channel = NotificationChannel(
            CHANNEL,
            getString(R.string.notification_channel),
            NotificationManager.IMPORTANCE_LOW, // no sound at each step
        )
        getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        lastStartId = startId
        if (intent?.action == ACTION_STOP) {
            if (worker == null) {
                stopSelf(startId) // nothing to stop: the request itself started the service
            } else {
                stop.set(true)
                val running = Compilation.state.value
                if (running is Compilation.Running) Compilation.set(running.copy(stopping = true))
            }
            return START_NOT_STICKY
        }
        if (worker != null) { // one disc at a time; Android still waits for startForeground()
            val running = Compilation.state.value
            if (running is Compilation.Running) goForeground(progressNotification(running))
            return START_NOT_STICKY
        }
        val job = intent?.getStringExtra(EXTRA_JOB)?.let(::JSONObject)
        if (job == null) {
            stopSelf(startId)
            return START_NOT_STICKY
        }
        val running = Compilation.Running(SystemClock.elapsedRealtime(), job.getString("name"))
        Compilation.set(running)
        goForeground(progressNotification(running))
        wakeLock = getSystemService(PowerManager::class.java)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "BDStyler:compilation")
            .apply { acquire(WAKE_LOCK_MS) }
        stop.set(false)
        shown = -1
        worker = thread(name = "compilation") { compile(job, running.start) }
        return START_NOT_STICKY
    }

    private fun goForeground(notification: Notification) {
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(ONGOING, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(ONGOING, notification)
        }
    }

    /** On the thread of the compilation. */
    private fun compile(job: JSONObject, start: Long) {
        val name = job.getString("name")
        val listener = ProgressListener { phase, message, done ->
            val now = Compilation.state.value as? Compilation.Running
                ?: Compilation.Running(start, name)
            val running = now.copy(phase = phase, message = message, done = done, stopping = stop.get())
            Compilation.set(running)
            showProgress(running)
        }
        val signal = StopSignal { stop.get() }
        val result = runCatching {
            val answer = if (job.optBoolean("project")) {
                Core.call(
                    this,
                    "compile_project",
                    job.getString("work_dir"),
                    job.getString("output_dir"),
                    job.getBoolean("draft"),
                    listener,
                    signal,
                )
            } else {
                Core.call(
                    this,
                    "compile_disc",
                    job.getString("work_dir"),
                    name,
                    job.getJSONObject("texts").toString(),
                    job.getString("output_dir"),
                    job.getBoolean("draft"),
                    listener,
                    signal,
                )
            }
            JSONObject(answer)
        }.onFailure { Log.e(TAG, "The compilation of the disc stopped", it) }
        val done = Compilation.Done(name, result, SystemClock.elapsedRealtime() - start)
        main.post { finish(done) }
    }

    private fun finish(done: Compilation.Done) {
        worker = null
        releaseWakeLock()
        Compilation.set(done)
        showOutcome(done)
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf(lastStartId) // unless a request came meanwhile
    }

    override fun onDestroy() {
        stop.set(true) // the process goes on until Python has stopped
        releaseWakeLock()
        super.onDestroy()
    }

    private fun releaseWakeLock() {
        wakeLock?.let { if (it.isHeld) it.release() }
        wakeLock = null
    }

    /** At most once a second, and only when the per mille changes. */
    private fun showProgress(running: Compilation.Running) {
        val perMille = (running.done * 1000).toInt()
        val now = SystemClock.elapsedRealtime()
        if (perMille == shown || now - shownAt < 1_000) return
        shown = perMille
        shownAt = now
        notify(ONGOING, progressNotification(running))
    }

    private fun progressNotification(running: Compilation.Running): Notification {
        val stopIntent = PendingIntent.getService(
            this,
            0,
            Intent(this, CompileService::class.java).setAction(ACTION_STOP),
            PendingIntent.FLAG_IMMUTABLE,
        )
        val stopAction = Notification.Action.Builder(
            null,
            getString(R.string.compile_stop),
            stopIntent,
        ).build()
        return Notification.Builder(this, CHANNEL)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(getString(R.string.notification_compiling, running.name))
            .setContentText(
                getString(phaseName(running.phase)) + " — " + percent(running.done),
            )
            .setProgress(1000, (running.done * 1000).toInt(), false)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setContentIntent(openApplication())
            .addAction(stopAction)
            .build()
    }

    private fun showOutcome(done: Compilation.Done) {
        val disc = done.result.getOrNull()
        val text = when {
            disc == null -> getString(R.string.compile_error)
            disc.getBoolean("ok") -> getString(R.string.notification_ready)
            disc.optString("outcome") == "cancelled" -> getString(R.string.compile_cancelled)
            else -> getString(R.string.notification_failed)
        }
        notify(
            FINISHED,
            Notification.Builder(this, CHANNEL)
                .setSmallIcon(R.drawable.ic_notification)
                .setContentTitle(done.name)
                .setContentText(text)
                .setContentIntent(openApplication())
                .setAutoCancel(true)
                .build(),
        )
    }

    private fun openApplication(): PendingIntent = PendingIntent.getActivity(
        this,
        0,
        Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
        PendingIntent.FLAG_IMMUTABLE,
    )

    /** Without the permission (Android 13 and later), the notification is not shown: the
     * compilation goes on all the same. */
    private fun notify(id: Int, notification: Notification) {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(POST_NOTIFICATIONS) != PERMISSION_GRANTED) {
            return
        }
        getSystemService(NotificationManager::class.java).notify(id, notification)
    }

    companion object {
        private const val EXTRA_JOB = "job"
        private const val ACTION_STOP = "fr.pprriieeuurr.bdstyler.STOP"

        /** Longer than any compilation: the lock is released when the compilation ends. */
        private const val WAKE_LOCK_MS = 24 * 3_600_000L

        /** Starts compiling `job`: `work_dir`, `name`, `texts` (identifier → text), `output_dir`
         * and `draft`, as `bridge.compile_disc()` takes them; or, with `project` true,
         * `work_dir`, `name`, `output_dir` and `draft` of a project of the editor
         * (`bridge.compile_project()`). */
        fun start(context: Context, job: JSONObject) {
            context.startForegroundService(
                Intent(context, CompileService::class.java).putExtra(EXTRA_JOB, job.toString()),
            )
        }

        /** Asks the compilation to stop: the core stops at its next step and removes what it
         * made. */
        fun stop(context: Context) {
            context.startService(Intent(context, CompileService::class.java).setAction(ACTION_STOP))
        }
    }
}
