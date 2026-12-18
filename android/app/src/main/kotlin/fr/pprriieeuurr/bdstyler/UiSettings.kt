package fr.pprriieeuurr.bdstyler

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf

/**
 * The look of the window of 2.0 (`core.settings.APPEARANCES`): dark, as in the concept drawings, light,
 * or as the system is. As the system is until the user chooses, as on the desktop.
 */
enum class Appearance(val key: String) {
    DARK("dark"),
    LIGHT("light"),
    SYSTEM("system"),
    ;

    /** Whether the surfaces are dark, the system being dark or not (`system`). */
    fun isDark(system: Boolean): Boolean = when (this) {
        DARK -> true
        LIGHT -> false
        SYSTEM -> system
    }

    companion object {
        /** The appearance saved under `key`: the system's if there is none, or if it is not one of ours. */
        fun of(key: String?): Appearance = entries.firstOrNull { it.key == key } ?: SYSTEM
    }
}

private const val FILE = "bdstyler_ui"
private const val APPEARANCE = "appearance"

/**
 * What the user chose about the look of the application, kept in the preferences of the phone. It
 * is read where it is used: a change shows at once, everywhere.
 */
class UiSettings(context: Context) {
    private val store = context.applicationContext.getSharedPreferences(FILE, Context.MODE_PRIVATE)

    /** The look of the window of 2.0. */
    var appearance by mutableStateOf(Appearance.of(store.getString(APPEARANCE, null)))
        private set

    fun chooseAppearance(next: Appearance) {
        appearance = next
        store.edit().putString(APPEARANCE, next.key).apply()
    }
}

/** The settings of the window, provided at the root of the application. */
val LocalUiSettings = staticCompositionLocalOf<UiSettings> { error("The settings are not provided") }
