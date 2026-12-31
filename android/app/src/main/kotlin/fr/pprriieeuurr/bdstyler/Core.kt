package fr.pprriieeuurr.bdstyler

import android.content.Context
import android.os.LocaleList
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

/**
 * The Python core of the application (`bdstyler_android.bridge`): Python starts once per process,
 * then the bridge is set up (ffmpeg and ffprobe of the application in its PATH, the language of
 * the phone). The screen and the compilation service share it.
 */
object Core {
    private var bridge: PyObject? = null

    /** The bridge, ready: the first call takes a few seconds (the standard library is unpacked). */
    @Synchronized
    fun bridge(context: Context): PyObject {
        bridge?.let { return it }
        val application = context.applicationContext
        if (!Python.isStarted()) Python.start(AndroidPlatform(application))
        val module = Python.getInstance().getModule("bdstyler_android.bridge")
        module.callAttr(
            "set_up",
            application.applicationInfo.nativeLibraryDir,
            application.filesDir.path,
            LocaleList.getDefault().toLanguageTags(),
            sharedMediaFolder().path,
            ownMediaFolder(application).path,
        )
        bridge = module
        return module
    }

    /** What the function `name` of the bridge answers: JSON, as all of them. */
    fun call(context: Context, name: String, vararg arguments: Any?): String =
        bridge(context).callAttr(name, *arguments).toString()
}

/** What the Python side calls while it works: see `bridge.ProgressListener`. `done`: the share of
 * the whole work, from 0 to 1. */
fun interface ProgressListener {
    fun report(phase: String, message: String, done: Double)
}

/** What the Python side asks regularly during a compilation: see `bridge.StopSignal`. */
fun interface StopSignal {
    fun stopRequested(): Boolean
}
