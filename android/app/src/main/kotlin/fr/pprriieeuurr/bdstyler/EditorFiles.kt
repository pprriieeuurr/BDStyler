package fr.pprriieeuurr.bdstyler

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Environment
import android.provider.DocumentsContract
import android.provider.MediaStore
import android.provider.OpenableColumns
import java.io.File
import java.io.IOException
import java.security.MessageDigest

/** The largest side of a picture shown in the editor: that of the menus. */
private const val SHOWN_SIDE = 1920

/**
 * The files that go in and out of the editor: the project itself, through the picker of Android,
 * and the pictures, sounds and subtitles that the disc takes, which ffmpeg reads by their path.
 */
class EditorFiles(private val context: Context) {

    /** Keeps the access to a file chosen, to write it back later. */
    fun keepAccess(uri: Uri) {
        val read = Intent.FLAG_GRANT_READ_URI_PERMISSION
        val both = read or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
        runCatching { context.contentResolver.takePersistableUriPermission(uri, both) }
            .recoverCatching { context.contentResolver.takePersistableUriPermission(uri, read) }
    }

    /** The name and the size (null: unknown) of a file chosen. */
    fun describe(uri: Uri): Pair<String, Long?> {
        val columns = arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE)
        context.contentResolver.query(uri, columns, null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) {
                val name = cursor.getString(0)
                val size = if (cursor.isNull(1)) null else cursor.getLong(1)
                if (name != null) return name to size
            }
        }
        return (uri.lastPathSegment?.substringAfterLast('/') ?: "file") to null
    }

    /** Copies a file chosen into `target`, `limit` bytes at most; `tooLarge` says a larger one,
     * with its name. */
    fun read(uri: Uri, target: File, limit: Long = Long.MAX_VALUE, tooLarge: Int = R.string.editor_not_project) {
        val source = context.contentResolver.openInputStream(uri) ?: throw IOException(uri.toString())
        source.use { input ->
            target.outputStream().use { output ->
                val buffer = ByteArray(1 shl 16)
                var total = 0L
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    total += count
                    if (total > limit) throw IOException(context.getString(tooLarge, describe(uri).first))
                    output.write(buffer, 0, count)
                }
            }
        }
    }

    /** Writes `source` over the file chosen; `begun` is run once that file has been emptied. */
    fun write(source: File, uri: Uri, begun: () -> Unit = {}) {
        val target = context.contentResolver.openOutputStream(uri, "wt") ?: throw IOException(uri.toString())
        target.use { output ->
            begun()
            source.inputStream().use { it.copyTo(output) }
        }
    }

    /** After a failure, removes the file chosen: the empty one that the picker made, or one that
     * the write had begun to replace (`begun`). A file that has content and that nothing has
     * written to, one chosen to be replaced, is kept. */
    fun discard(uri: Uri, begun: Boolean) {
        runCatching {
            if (begun || describe(uri).second == 0L) {
                DocumentsContract.deleteDocument(context.contentResolver, uri)
            }
        }
    }

    /** The path of a file chosen with the picker of Android, where it gives one away: a file of
     * the storage of the phone or of a card, one that Downloads knows by its path, or one of the
     * media of the phone that the application may read. */
    @Suppress("DEPRECATION") // the paths that Python and ffmpeg read
    fun pathOf(uri: Uri): File? {
        if (!DocumentsContract.isDocumentUri(context, uri)) return null
        val id = DocumentsContract.getDocumentId(uri)
        return when (uri.authority) {
            "com.android.externalstorage.documents" -> {
                val volume = id.substringBefore(':')
                val relative = id.substringAfter(':', "")
                val root = when (volume) {
                    "primary" -> Environment.getExternalStorageDirectory()
                    "home" -> Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOCUMENTS)
                    else -> File("/storage/$volume")
                }
                if (relative.isEmpty()) null else File(root, relative)
            }
            "com.android.providers.downloads.documents" -> when {
                id.startsWith("raw:") -> File(id.removePrefix("raw:"))
                id.startsWith("msf:") -> mediaPath(id.removePrefix("msf:"))
                else -> null
            }
            "com.android.providers.media.documents" -> mediaPath(id.substringAfter(':'))
            else -> null
        }
    }

    /** The path of a file that MediaStore knows by its number, if the application sees it. */
    @Suppress("DEPRECATION") // DATA: the path
    private fun mediaPath(number: String): File? {
        val row = number.toLongOrNull() ?: return null
        return runCatching {
            context.contentResolver.query(
                MediaStore.Files.getContentUri("external"),
                arrayOf(MediaStore.MediaColumns.DATA),
                "${MediaStore.MediaColumns._ID} = ?",
                arrayOf(row.toString()),
                null,
            )?.use { cursor -> if (cursor.moveToFirst()) cursor.getString(0) else null }
        }.getOrNull()?.let(::File)
    }

    /**
     * The path where the application reads a file chosen: its own, if the application can open
     * it there; else a copy of it in Download/BDStyler/Media, under the same name (in a folder
     * "2", "3"… if another file has it), so that a project keeps the name of the file.
     */
    fun localFile(uri: Uri): File {
        pathOf(uri)?.takeIf(::opens)?.let { return it }
        val name = safeName(describe(uri).first)
        val temporary = File(context.cacheDir, "import.tmp")
        read(uri, temporary)
        val shared = sharedMediaFolder()
        val base = if (shared.isDirectory || shared.mkdirs()) {
            shared
        } else {
            ownMediaFolder(context).apply { mkdirs() }
        }
        try {
            for (number in 1..100) {
                val folder = if (number == 1) base else File(base, number.toString()).apply { mkdirs() }
                val target = File(folder, name)
                if (!target.exists()) {
                    temporary.copyTo(target)
                    return target
                }
                if (runCatching { sameContent(target, temporary) }.getOrDefault(false)) return target
            }
        } finally {
            temporary.delete()
        }
        throw IOException(name)
    }

    /**
     * The path where the application reads a file that it only reads once (a file of chapters):
     * its own, if the application can open it there; else a copy in the cache, under the same
     * name, cut after `limit` + 1 bytes (enough for the reader to say that it is too big).
     */
    fun cacheCopy(uri: Uri, limit: Int = 1 shl 20): File {
        pathOf(uri)?.takeIf(::opens)?.let { return it }
        val folder = File(context.cacheDir, "chosen").apply { mkdirs() }
        val target = File(folder, safeName(describe(uri).first))
        val source = context.contentResolver.openInputStream(uri) ?: throw IOException(uri.toString())
        source.use { input ->
            target.outputStream().use { output ->
                val buffer = ByteArray(1 shl 16)
                var left = limit + 1
                while (left > 0) {
                    val count = input.read(buffer, 0, minOf(buffer.size, left))
                    if (count < 0) break
                    output.write(buffer, 0, count)
                    left -= count
                }
            }
        }
        return target
    }

    private fun opens(file: File): Boolean =
        runCatching { file.inputStream().use { it.read() } }.isSuccess

    /** A name that the storage of Android takes. */
    private fun safeName(name: String): String =
        name.map { if (it in "\"*/:<>?\\|" || it < ' ') '_' else it }
            .joinToString("")
            .takeLast(200)
            .ifBlank { "file" }

    private fun sameContent(first: File, second: File): Boolean =
        first.length() == second.length() && digest(first).contentEquals(digest(second))

    private fun digest(file: File): ByteArray {
        val sha = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buffer = ByteArray(1 shl 16)
            while (true) {
                val count = input.read(buffer)
                if (count < 0) break
                sha.update(buffer, 0, count)
            }
        }
        return sha.digest()
    }

    /** The width and height of a picture, 0 if unreadable. */
    fun pictureSize(path: String): Pair<Int, Int> {
        val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(path, options)
        return maxOf(0, options.outWidth) to maxOf(0, options.outHeight)
    }

    /** A picture, reduced to at most [SHOWN_SIDE] on its larger side; null if unreadable. */
    fun picture(path: String): Bitmap? {
        val (width, height) = pictureSize(path)
        if (width == 0 || height == 0) return null
        var sample = 1
        while (maxOf(width, height) / sample > SHOWN_SIDE) sample *= 2
        return BitmapFactory.decodeFile(path, BitmapFactory.Options().apply { inSampleSize = sample })
    }

    /** The key frame of a video nearest to `atMs`: 0 for the first one, as a menu with a video
     * background starts. */
    fun videoFrame(path: String, atMs: Long): Bitmap? {
        val retriever = MediaMetadataRetriever()
        return try {
            retriever.setDataSource(path)
            retriever.getFrameAtTime(atMs * 1_000)?.let { frame ->
                val side = maxOf(frame.width, frame.height)
                if (side <= SHOWN_SIDE) {
                    frame
                } else {
                    Bitmap.createScaledBitmap(
                        frame,
                        frame.width * SHOWN_SIDE / side,
                        frame.height * SHOWN_SIDE / side,
                        true,
                    )
                }
            }
        } finally {
            retriever.release()
        }
    }
}
