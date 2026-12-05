package fr.pprriieeuurr.bdstyler

import androidx.annotation.StringRes
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.text.font.FontFamily
import java.util.Locale
import org.json.JSONArray
import org.json.JSONObject

/** The name of a phase of the Python side: `sample_disc.PHASES`, `films_disc` (analyze, compile,
 * check). */
@StringRes
fun phaseName(phase: String): Int = when (phase) {
    "film" -> R.string.phase_film
    "analyze" -> R.string.phase_analyze
    "compile" -> R.string.phase_compile
    else -> R.string.phase_check
}

/** `value` with one decimal, as the language of the phone writes it (1.5, 1,5). */
fun decimal(value: Double): String = String.format(Locale.getDefault(), "%.1f", value)

/** `share` (from 0 to 1) in per cent, with one decimal. */
fun percent(share: Double): String = decimal(share * 100) + " %"

/** `bytes` in gigabytes (10⁹), with one decimal. */
fun gigabytes(bytes: Long): String = decimal(bytes / 1e9)

/** A length of time: "42 s", "3 min 05 s", "1 h 02 min". */
fun duration(milliseconds: Long): String {
    val seconds = milliseconds / 1_000
    return when {
        seconds < 60 -> "$seconds s"
        seconds < 3_600 -> String.format(Locale.ROOT, "%d min %02d s", seconds / 60, seconds % 60)
        else -> String.format(Locale.ROOT, "%d h %02d min", seconds / 3_600, seconds / 60 % 60)
    }
}

fun JSONObject.stringOrEmpty(name: String): String = if (isNull(name)) "" else getString(name)

fun JSONArray.strings(): List<String> = List(length()) { getString(it) }

fun JSONArray.objects(): List<JSONObject> = List(length()) { getJSONObject(it) }

@Composable
fun ErrorText(text: String) = Text(text, color = MaterialTheme.colorScheme.error)

@Composable
fun StackTrace(error: Throwable) = Text(
    error.stackTraceToString(),
    fontFamily = FontFamily.Monospace,
    style = MaterialTheme.typography.bodySmall,
)
