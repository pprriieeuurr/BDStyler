package fr.pprriieeuurr.bdstyler

import android.Manifest.permission.READ_EXTERNAL_STORAGE
import android.Manifest.permission.READ_MEDIA_AUDIO
import android.Manifest.permission.READ_MEDIA_IMAGES
import android.Manifest.permission.READ_MEDIA_VIDEO
import android.Manifest.permission.READ_MEDIA_VISUAL_USER_SELECTED
import android.Manifest.permission.WRITE_EXTERNAL_STORAGE
import android.content.ContentUris
import android.content.Context
import android.content.pm.PackageManager.PERMISSION_GRANTED
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.util.Log
import java.io.File

/**
 * A video of the phone, as MediaStore knows it. ffmpeg reads it by its path (`path`): Android lets
 * the programs of an application read the videos it has access to by their path, through its
 * file system of shared storage (Android 11 and later; before, the permission to read storage).
 */
data class Video(
    val id: Long,
    val path: String,
    val name: String,
    val folder: String,
    val durationMs: Long,
    val bytes: Long,
    val uri: Uri,
)

/** What to ask to read the videos, and up to Android 10 to write the image into Download. */
fun videoPermissions(): Array<String> = when {
    Build.VERSION.SDK_INT >= 34 -> arrayOf(READ_MEDIA_VIDEO, READ_MEDIA_VISUAL_USER_SELECTED)
    Build.VERSION.SDK_INT >= 33 -> arrayOf(READ_MEDIA_VIDEO)
    Build.VERSION.SDK_INT >= 30 -> arrayOf(READ_EXTERNAL_STORAGE)
    else -> arrayOf(READ_EXTERNAL_STORAGE, WRITE_EXTERNAL_STORAGE)
}

/** What to ask to find the files of a project: its videos, pictures and sounds. */
fun mediaPermissions(): Array<String> = when {
    Build.VERSION.SDK_INT >= 34 -> videoPermissions() + arrayOf(READ_MEDIA_IMAGES, READ_MEDIA_AUDIO)
    Build.VERSION.SDK_INT >= 33 -> arrayOf(READ_MEDIA_VIDEO, READ_MEDIA_IMAGES, READ_MEDIA_AUDIO)
    else -> videoPermissions()
}

/** Whether to ask for [mediaPermissions] before reading the files of a project: not when Android
 * already lets the application see them, or those the user chose (Android 14 and later), which
 * asking again would show anew. */
fun needsMediaPermissions(context: Context): Boolean {
    fun granted(permission: String) = context.checkSelfPermission(permission) == PERMISSION_GRANTED
    return when {
        Build.VERSION.SDK_INT >= 34 -> !granted(READ_MEDIA_AUDIO) ||
            !(granted(READ_MEDIA_VISUAL_USER_SELECTED) || granted(READ_MEDIA_VIDEO) && granted(READ_MEDIA_IMAGES))
        Build.VERSION.SDK_INT >= 33 ->
            !(granted(READ_MEDIA_VIDEO) && granted(READ_MEDIA_IMAGES) && granted(READ_MEDIA_AUDIO))
        else -> !canReadVideos(context)
    }
}

/** Can the application read videos: all of them, or those the user chose (Android 14 and later)? */
fun canReadVideos(context: Context): Boolean {
    fun granted(permission: String) = context.checkSelfPermission(permission) == PERMISSION_GRANTED
    return when {
        Build.VERSION.SDK_INT >= 34 ->
            granted(READ_MEDIA_VIDEO) || granted(READ_MEDIA_VISUAL_USER_SELECTED)
        Build.VERSION.SDK_INT >= 33 -> granted(READ_MEDIA_VIDEO)
        Build.VERSION.SDK_INT >= 30 -> granted(READ_EXTERNAL_STORAGE)
        else -> granted(READ_EXTERNAL_STORAGE) && granted(WRITE_EXTERNAL_STORAGE)
    }
}

/** Does the application see every video? Android 14 and later can limit it to those the user
 * chose: asking again shows the choice of Android, where the user can add others. */
fun seesAllVideos(context: Context): Boolean = if (Build.VERSION.SDK_INT >= 34) {
    context.checkSelfPermission(READ_MEDIA_VIDEO) == PERMISSION_GRANTED
} else {
    canReadVideos(context)
}

/** The videos that the application can read, the most recent first. Slow: not on the main thread. */
@Suppress("DEPRECATION") // DATA: the path, which ffmpeg needs; still given on every version
fun queryVideos(context: Context): List<Video> {
    val collection = if (Build.VERSION.SDK_INT >= 29) {
        MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL)
    } else {
        MediaStore.Video.Media.EXTERNAL_CONTENT_URI
    }
    val columns = arrayOf(
        MediaStore.Video.Media._ID,
        MediaStore.Video.Media.DATA,
        MediaStore.Video.Media.DISPLAY_NAME,
        MediaStore.Video.Media.BUCKET_DISPLAY_NAME,
        MediaStore.Video.Media.DURATION,
        MediaStore.Video.Media.SIZE,
    )
    val videos = mutableListOf<Video>()
    val order = "${MediaStore.Video.Media.DATE_ADDED} DESC"
    context.contentResolver.query(collection, columns, null, null, order)?.use { cursor ->
        val (id, data, name, folder, duration, size) = columns.map(cursor::getColumnIndexOrThrow)
        while (cursor.moveToNext()) {
            val path = cursor.getString(data) ?: continue
            if (!File(path).canRead()) continue // on a removed card, or not granted after all
            videos += Video(
                id = cursor.getLong(id),
                path = path,
                name = cursor.getString(name) ?: File(path).name,
                folder = cursor.getString(folder) ?: "",
                durationMs = cursor.getLong(duration),
                bytes = cursor.getLong(size),
                uri = ContentUris.withAppendedId(collection, cursor.getLong(id)),
            )
        }
    }
    return videos
}

private operator fun <T> List<T>.component6(): T = this[5]

/** Where the images of the discs go: Download/BDStyler, which every file manager shows. */
@Suppress("DEPRECATION") // the path, which Python needs; writing there by path is allowed
fun discImagesFolder(): File =
    File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "BDStyler")

/** Where the pictures, sounds and subtitles that the editor copies go: Download/BDStyler/Media. */
fun sharedMediaFolder(): File = File(discImagesFolder(), "Media")

/** Where they go when [sharedMediaFolder] cannot be written: storage of the application. */
fun ownMediaFolder(context: Context): File = File(context.getExternalFilesDir(null) ?: context.filesDir, "media")

/** Where a disc is prepared and compiled before its image is written: storage of the application,
 * as large as the shared one, emptied each time. */
fun discWorkFolder(context: Context): File =
    File(context.getExternalFilesDir(null) ?: context.filesDir, "disc")

/** The paths of the files that the application sees: the media it may read, and its own files.
 * Slow: not on the main thread. */
@Suppress("DEPRECATION") // DATA: the path, as queryVideos
fun queryMediaPaths(context: Context): List<String> {
    val paths = mutableListOf<String>()
    runCatching {
        val collection = MediaStore.Files.getContentUri("external")
        val columns = arrayOf(MediaStore.MediaColumns.DATA)
        context.contentResolver.query(collection, columns, null, null, null)?.use { cursor ->
            while (cursor.moveToNext()) cursor.getString(0)?.let(paths::add)
        }
    }.onFailure { Log.w("BDStyler", "The files could not be listed", it) }
    return paths
}

/** Where a project of the editor is compiled: emptied each time, as [discWorkFolder]. */
fun editWorkFolder(context: Context): File =
    File(context.getExternalFilesDir(null) ?: context.filesDir, "edit")
