package fr.pprriieeuurr.bdstyler

import androidx.compose.ui.unit.IntRect
import org.json.JSONObject

/** The project open in the editor, as `Editor.state()` of `bdstyler_android.editor` gives it
 * (tests/test_android_editor_kotlin.py checks that the names read here are those it writes). */
data class ProjectState(
    val name: String,
    val fileName: String?,
    val uri: String,
    val dirty: Boolean,
    val canUndo: Boolean,
    val canRedo: Boolean,
    /** Whether elements were copied or cut, to be pasted into a menu of this project or another. */
    val canPaste: Boolean,
    val disc: DiscState,
    val firstPlay: ActionState,
    val topMenuId: String?,
    val menus: List<MenuState>,
    val titles: List<TitleState>,
    /** The languages by which a button can choose a sound or subtitles (ISO 639-2). */
    val soundLanguages: List<String>,
    val textLanguages: List<String>,
    val emptySlots: Int,
    val missing: List<MissingFile>,
    val issues: List<IssueState>,
    val palette: List<PaletteColor>,
    val variants: List<VariantState>,
) {
    fun title(id: String?): TitleState? = titles.firstOrNull { it.id == id }

    /** The menu of that identifier: a menu of the disc, or the pop-up menu of a title. The menus that
     * a button can lead to are `menus` alone. */
    fun menu(id: String?): MenuState? = menus.firstOrNull { it.id == id } ?: popupOwner(id)?.popup

    /** The title whose pop-up menu has that identifier; null: a menu of the disc, or none. */
    fun popupOwner(id: String?): TitleState? = titles.firstOrNull { it.popup != null && it.popup.id == id }
}

data class DiscState(
    val volumeLabel: String,
    val videoFormat: String,
    val frameRate: String,
    val discType: String,
    val videoQuality: String,
    val subtitleSize: String,
    val subtitleColor: String,
    val subtitleOutline: String,
    val subtitleMargin: String,
    val subtitleBox: String,
    val subtitleFont: String,
    val ac3BitRate: String,
    val normalizeLoudness: String,
)

/** An action of a button, of the end of a title or of the start of the disc. */
data class ActionState(
    val kind: String = "none",
    val titleId: String? = null,
    val menuId: String? = null,
    val chapterNumber: Int = 1,
    val streamNumber: Int? = null,
    /** The titles that "play_titles" plays, in their order. */
    val titleIds: List<String> = emptyList(),
    /** The language of "set_audio" or "set_subtitle" chosen by language; null: by number. */
    val language: String? = null,
) {
    /** As `Editor.op_set_actions` takes it. */
    fun toMap(): Map<String, Any?> = mapOf(
        "kind" to kind,
        "title_id" to titleId,
        "menu_id" to menuId,
        "chapter_number" to chapterNumber,
        "stream_number" to streamNumber,
        "title_ids" to titleIds,
        "language" to language,
    )
}

data class MenuState(
    val id: String,
    val name: String,
    val width: Int,
    val height: Int,
    /** Whether the menu has the size of the disc: another size must be converted before the disc is made. */
    val burnable: Boolean,
    val background: BackgroundState,
    val music: String?,
    /** Whether its clip plays again and again (a music): a length can be chosen for it. */
    val moves: Boolean,
    /** The length chosen for that clip, in seconds; 0: automatic. */
    val clipDuration: Int,
    /** What the player does once the menu has been shown for its length; null: nothing. */
    val endAction: ActionState?,
    /** Whether something follows the menu: its length then counts, for a still one too. */
    val ends: Boolean,
    /** The fades of its music at the start and at the end of the clip, in seconds. */
    val fadeIn: Int,
    val fadeOut: Int,
    val defaultButtonId: String?,
    val shownDefaultId: String?,
    /** The groups of elements (made on the computer), each the identifiers of its members. */
    val groups: List<List<String>>,
    val elements: List<ElementState>,
) {
    /** The elements selected with the one of that identifier: those of its group that are seen,
     * itself among them, in the order of the drawing; a group goes together, as on the computer. */
    fun withGroup(id: String): List<String> {
        val members = groups.firstOrNull { id in it } ?: return listOf(id)
        return elements.filter { it.id == id || (it.visible && it.id in members) }.map { it.id }
    }
}

data class BackgroundState(
    val kind: String,
    val color: String,
    val image: String?,
    val video: String?,
    val fit: String,
)

/** An element of a menu. `x`, `y`, `width` and `height`: the box by which it is placed in the
 * menu, which `Editor.op_set_rect` takes back; a shape turned by a quarter fills it, and one
 * turned by another angle is drawn about its centre, beyond it. */
data class ElementState(
    val id: String,
    val kind: String,
    val name: String,
    val summary: String,
    val x: Int,
    val y: Int,
    val width: Int,
    val height: Int,
    val visible: Boolean,
    val locked: Boolean,
    val content: ElementContent,
)

/** What an element holds, according to its kind. */
sealed interface ElementContent {
    data class Words(
        val text: String,
        val font: FontState,
        val color: String,
        val align: String,
        val outlineColor: String,
        val outlineWidth: Int,
        val shadow: ShadowState,
    ) : ElementContent

    /** `opacity`: percent. */
    data class Picture(val path: String?, val fit: String, val missing: Boolean, val opacity: Int) :
        ElementContent

    /** `rotation` and `gradientAngle`: degrees clockwise. */
    data class Shape(
        val shape: String,
        val fill: String,
        val strokeColor: String,
        val strokeWidth: Int,
        val cornerRadius: Int,
        val rotation: Int,
        val gradient: Boolean,
        val gradientColor: String,
        val gradientAngle: Int,
        val shadow: ShadowState,
    ) : ElementContent

    /** `imagePath`: the picture that the three states share, fitted as `imageFit` says, and
     * `imageMissing`: its file is not there. */
    data class Push(
        val label: String,
        val font: FontState,
        /** The outline and the shadow of the label, the same in the three states. */
        val outlineColor: String,
        val outlineWidth: Int,
        val shadow: ShadowState,
        val cornerRadius: Int,
        val imagePath: String?,
        val imageFit: String,
        val imageMissing: Boolean,
        val looks: Map<String, LookState>,
        val navigation: Map<String, String?>,
        val actions: List<ActionState>,
        val thumbnailTitleId: String?,
        val thumbnailTime: String,
        /** The box of a label apart from the video picture, on the menu; null for one in the button. */
        val labelBox: IntRect?,
        /** Where the label is: "inside", a side of the picture, or empty for one placed over it. */
        val labelPlace: String,
    ) : ElementContent
}

data class FontState(val size: Int, val bold: Boolean, val italic: Boolean)

/** The shadow under a text or a shape: whether it is drawn, and how (pixels of the menu). */
data class ShadowState(val shown: Boolean, val color: String, val dx: Int, val dy: Int, val blur: Int)

/** The look of a button in one of its states; `imagePath`: the picture of that state alone, if it has one. */
data class LookState(
    val fill: String,
    val borderColor: String,
    val borderWidth: Int,
    val textColor: String,
    val imagePath: String?,
    val imageMissing: Boolean,
)

data class TitleState(
    val id: String,
    val name: String,
    /** Where the video is on the phone (null: the title has none yet). */
    val path: String?,
    val file: String,
    /** Photos in place of a video, a slideshow made on the computer: its chapters follow them. */
    val slideshow: Boolean,
    val missing: Boolean,
    val symbol: String,
    val status: String,
    val details: List<String>,
    val durationMs: Long,
    val encoding: String,
    val deinterlace: String,
    val endAction: ActionState,
    /** The menu that the Pop-up key of the remote shows over the title (null: none). */
    val popup: MenuState?,
    val chapters: List<ChapterState>,
    val sourceChapters: Int,
    /** How many pages the chapter menu of the title has (0: it has none). */
    val chapterMenuPages: Int,
    /** Why its chapter menu cannot be generated, or updated when it has pages (empty if it can). */
    val chapterMenuReason: String,
    val audio: List<AudioState>,
    val subtitles: List<SubtitleState>,
)

data class ChapterState(val time: String, val name: String)

data class AudioState(
    val streamIndex: Int,
    val enabled: Boolean,
    val language: String,
    val label: String,
    val number: Int?,
    /** What the disc does with the sound: `auto` (AC-3 as always) or `keep` (the original sound). */
    val mode: String,
    /** What the track becomes on the disc, in the language of the phone (empty if it is not burned). */
    val becomes: String,
    /** Why the original sound asked for cannot be kept (empty if it can, or was not asked). */
    val why: String,
)

data class SubtitleState(
    val enabled: Boolean,
    val language: String,
    val label: String,
    val default: Boolean,
    val file: Boolean,
    val number: Int?,
    /** The color of the letters of this track, `white` or `yellow`; empty: the disc's. */
    val color: String,
    /** The height of the letters of this track, `small`, `normal` or `large`; empty: the disc's. */
    val size: String,
    /** Whether the track is drawn from a text, so that it can have a color and a size of its own. */
    val drawn: Boolean,
    /** The time shift of the track in milliseconds: positive delays it, negative advances it. */
    val offsetMs: Int,
    /** Whether the track goes to the disc once checked, so that it can be shifted (a copied one too). */
    val onDisc: Boolean,
    /** Whether the pictures of the track are flagged as forced subtitles (experimental). */
    val forced: Boolean,
    /** Whether the track can be forced: not a copied PGS track, which keeps the flags it has. */
    val forceable: Boolean,
    /** Whether the track keeps the colors and the places of its ASS or SSA file (experimental). */
    val keepStyles: Boolean,
    /** Whether the track is drawn from an ASS or SSA file or stream, so it has styles to keep. */
    val styled: Boolean,
)

data class MissingFile(
    val path: String,
    val name: String,
    val written: String,
    val kind: String,
    val usedBy: List<String>,
)

data class IssueState(
    val severity: String,
    val message: String,
    val menuId: String?,
    val elementId: String?,
    val titleId: String?,
)

data class PaletteColor(val color: String, val count: Int)

data class VariantState(val key: String, val name: String, val current: Boolean)

/** A value that a list of the editor offers, with its name in the language of the phone. */
data class Choice(val key: String, val name: String)

/** A template offered for a new project; `user`: one of the user's, that `fileName` shares. */
data class TemplateChoice(
    val key: String,
    val name: String,
    val description: String,
    val user: Boolean,
    val fileName: String,
)

/** A language of tracks: its ISO 639-2 code and the two letters that Android names. */
data class Language(val code: String, val two: String)

/** What the lists of the editor offer (`bridge.editor_choices`). */
data class Choices(
    val templates: List<TemplateChoice>,
    val languages: List<Language>,
    private val lists: Map<String, List<Choice>>,
) {
    fun list(name: String): List<Choice> = lists[name].orEmpty()
}

/** What stands in the way of compiling the project (`bridge.editor_check`). */
data class CheckState(
    val errors: List<String>,
    val warnings: List<String>,
    val sizeBound: Long?,
    val free: Long?,
    val needed: Long?,
)

/**
 * How full the disc may get (`bridge.editor_usage`): what the size gauge of the toolbar shows.
 * `level` is `unknown`, `incomplete`, `fits`, `tight`, `may_exceed` or `exceeds`; `sizeBound` and
 * `fraction` are null while the size is not known; `lines` say it in sentences.
 */
data class UsageState(
    val disc: String,
    val picture: String,
    val room: Long,
    val sizeBound: Long?,
    val fraction: Double?,
    val level: String,
    val fitted: Boolean,
    val belowFloor: Boolean,
    val problem: String,
    val lines: List<String>,
)

/** Unsaved changes kept from before (`bridge.editor_recoverable`). */
data class RecoveryEntry(val session: String, val name: String, val savedAt: String)

/** What the disc tried with the remote control shows (`bridge.editor_simulate`). */
data class SimulationState(
    /** `menu`, `movie` or `stopped`. */
    val screen: String,
    /** The menu on the screen, a pop-up menu over its film; null: a film, or the stop. */
    val menuId: String?,
    /** The button of that menu that has the keys of the remote. */
    val focus: String?,
    /** What stands for the film, or for the stop, in sentences. */
    val lines: List<String>,
    /** The chapter playing, from 1, and where each one is on a timeline of the film, from 0 to 1. */
    val chapter: Int,
    val chapters: List<Pair<Float, Float>>,
    /** Whether the menu shown ends after its length, which the "end" key then stands for. */
    val menuEnds: Boolean,
    /** What the last key did. */
    val message: String,
    /** Why only the menus are simulated; empty: the whole disc is. */
    val problem: String,
    /** Whether the button that has the keys is drawn activated, for a moment after a press. */
    val pressed: Boolean = false,
)

fun JSONObject.stringOrNull(name: String): String? = if (isNull(name)) null else getString(name)

private fun JSONObject.intOrNull(name: String): Int? = if (isNull(name)) null else getInt(name)

private fun <T> JSONObject.list(name: String, parse: (JSONObject) -> T): List<T> =
    getJSONArray(name).objects().map(parse)

fun parseProject(state: JSONObject): ProjectState {
    val disc = state.getJSONObject("disc")
    return ProjectState(
        name = state.getString("name"),
        fileName = state.stringOrNull("file_name"),
        uri = state.getString("uri"),
        dirty = state.getBoolean("dirty"),
        canUndo = state.getBoolean("can_undo"),
        canRedo = state.getBoolean("can_redo"),
        canPaste = state.getBoolean("can_paste"),
        disc = DiscState(
            volumeLabel = disc.getString("volume_label"),
            videoFormat = disc.getString("video_format"),
            frameRate = disc.getString("frame_rate"),
            discType = disc.getString("disc_type"),
            videoQuality = disc.getString("video_quality"),
            subtitleSize = disc.getString("subtitle_size"),
            subtitleColor = disc.getString("subtitle_color"),
            subtitleOutline = disc.getString("subtitle_outline"),
            subtitleMargin = disc.getString("subtitle_margin"),
            subtitleBox = disc.getString("subtitle_box"),
            subtitleFont = disc.getString("subtitle_font"),
            ac3BitRate = disc.getString("ac3_bit_rate"),
            normalizeLoudness = disc.getString("normalize_loudness"),
        ),
        firstPlay = parseAction(state.getJSONObject("first_play")),
        topMenuId = state.stringOrNull("top_menu_id"),
        menus = state.list("menus", ::parseMenu),
        titles = state.list("titles", ::parseTitle),
        soundLanguages = state.getJSONArray("sound_languages").strings(),
        textLanguages = state.getJSONArray("text_languages").strings(),
        emptySlots = state.getInt("empty_slots"),
        missing = state.list("missing") {
            MissingFile(
                path = it.getString("path"),
                name = it.getString("name"),
                written = it.getString("written"),
                kind = it.getString("kind"),
                usedBy = it.getJSONArray("used_by").strings(),
            )
        },
        issues = state.list("issues") {
            IssueState(
                severity = it.getString("severity"),
                message = it.getString("message"),
                menuId = it.stringOrNull("menu_id"),
                elementId = it.stringOrNull("element_id"),
                titleId = it.stringOrNull("title_id"),
            )
        },
        palette = state.list("palette") { PaletteColor(it.getString("color"), it.getInt("count")) },
        variants = state.list("variants") {
            VariantState(it.getString("key"), it.getString("name"), it.getBoolean("current"))
        },
    )
}

private fun parseAction(action: JSONObject) = ActionState(
    kind = action.getString("kind"),
    titleId = action.stringOrNull("title_id"),
    menuId = action.stringOrNull("menu_id"),
    chapterNumber = action.getInt("chapter_number"),
    streamNumber = action.intOrNull("stream_number"),
    titleIds = action.getJSONArray("title_ids").strings(),
    language = action.stringOrNull("language"),
)

private fun parseMenu(menu: JSONObject): MenuState {
    val background = menu.getJSONObject("background")
    return MenuState(
        id = menu.getString("id"),
        name = menu.getString("name"),
        width = menu.getInt("width"),
        height = menu.getInt("height"),
        burnable = menu.getBoolean("burnable"),
        background = BackgroundState(
            kind = background.getString("kind"),
            color = background.getString("color"),
            image = background.stringOrNull("image"),
            video = background.stringOrNull("video"),
            fit = background.getString("fit"),
        ),
        music = menu.stringOrNull("music"),
        moves = menu.getBoolean("moves"),
        clipDuration = menu.getInt("clip_duration"),
        endAction = menu.optJSONObject("end_action")?.let(::parseAction),
        ends = menu.getBoolean("ends"),
        fadeIn = menu.getInt("fade_in"),
        fadeOut = menu.getInt("fade_out"),
        defaultButtonId = menu.stringOrNull("default_button_id"),
        shownDefaultId = menu.stringOrNull("shown_default_id"),
        groups = menu.getJSONArray("groups").let { all -> List(all.length()) { all.getJSONArray(it).strings() } },
        elements = menu.list("elements", ::parseElement),
    )
}

private fun parseFont(element: JSONObject): FontState {
    val font = element.getJSONObject("font")
    return FontState(font.getInt("size"), font.getBoolean("bold"), font.getBoolean("italic"))
}

private fun parseShadow(element: JSONObject) = ShadowState(
    element.getBoolean("shadow"),
    element.getString("shadow_color"),
    element.getInt("shadow_dx"),
    element.getInt("shadow_dy"),
    element.getInt("shadow_blur"),
)

private fun parseElement(element: JSONObject): ElementState {
    val kind = element.getString("kind")
    val content = when (kind) {
        "text" -> ElementContent.Words(
            element.getString("text"),
            parseFont(element),
            element.getString("color"),
            element.getString("align"),
            element.getString("outline_color"),
            element.getInt("outline_width"),
            parseShadow(element),
        )
        "image" -> ElementContent.Picture(
            element.stringOrNull("path"),
            element.getString("fit"),
            element.getBoolean("missing"),
            element.getInt("opacity"),
        )
        "shape" -> ElementContent.Shape(
            element.getString("shape"),
            element.getString("fill"),
            element.getString("stroke_color"),
            element.getInt("stroke_width"),
            element.getInt("corner_radius"),
            element.getInt("rotation"),
            element.getBoolean("gradient"),
            element.getString("gradient_color"),
            element.getInt("gradient_angle"),
            parseShadow(element),
        )
        else -> {
            val style = element.getJSONObject("style")
            val navigation = element.getJSONObject("navigation")
            ElementContent.Push(
                label = element.getString("label"),
                font = parseFont(element),
                outlineColor = style.getString("text_outline_color"),
                outlineWidth = style.getInt("text_outline_width"),
                shadow = ShadowState(
                    style.getBoolean("text_shadow"),
                    style.getString("text_shadow_color"),
                    style.getInt("text_shadow_dx"),
                    style.getInt("text_shadow_dy"),
                    style.getInt("text_shadow_blur"),
                ),
                cornerRadius = style.getInt("corner_radius"),
                imagePath = style.stringOrNull("image_path"),
                imageFit = style.getString("image_fit"),
                imageMissing = style.getBoolean("image_missing"),
                looks = listOf("normal", "selected", "activated").associateWith { state ->
                    val look = style.getJSONObject(state)
                    LookState(
                        look.getString("fill"),
                        look.getString("border_color"),
                        look.getInt("border_width"),
                        look.getString("text_color"),
                        look.stringOrNull("image_path"),
                        look.getBoolean("image_missing"),
                    )
                },
                navigation = listOf("up", "down", "left", "right")
                    .associateWith { navigation.stringOrNull(it) },
                actions = element.list("actions", ::parseAction),
                thumbnailTitleId = element.stringOrNull("thumbnail_title_id"),
                thumbnailTime = element.getString("thumbnail_time"),
                labelBox = element.optJSONArray("label_box")?.let {
                    IntRect(it.getInt(0), it.getInt(1), it.getInt(0) + it.getInt(2), it.getInt(1) + it.getInt(3))
                },
                labelPlace = element.getString("label_place"),
            )
        }
    }
    return ElementState(
        id = element.getString("id"),
        kind = kind,
        name = element.getString("name"),
        summary = element.getString("summary"),
        x = element.getInt("x"),
        y = element.getInt("y"),
        width = element.getInt("width"),
        height = element.getInt("height"),
        visible = element.getBoolean("visible"),
        locked = element.getBoolean("locked"),
        content = content,
    )
}

private fun parseTitle(title: JSONObject) = TitleState(
    id = title.getString("id"),
    name = title.getString("name"),
    path = title.stringOrNull("path"),
    file = title.getString("file"),
    slideshow = title.getBoolean("slideshow"),
    missing = title.getBoolean("missing"),
    symbol = title.getString("symbol"),
    status = title.getString("status"),
    details = title.getJSONArray("details").strings(),
    durationMs = title.getLong("duration_ms"),
    encoding = title.getString("encoding"),
    deinterlace = title.getString("deinterlace"),
    endAction = parseAction(title.getJSONObject("end_action")),
    popup = title.optJSONObject("popup")?.let(::parseMenu),
    chapters = title.list("chapters") { ChapterState(it.getString("time"), it.getString("name")) },
    sourceChapters = title.getInt("source_chapters"),
    chapterMenuPages = title.getInt("chapter_menu_pages"),
    chapterMenuReason = title.getString("chapter_menu_reason"),
    audio = title.list("audio") {
        AudioState(
            it.getInt("stream_index"),
            it.getBoolean("enabled"),
            it.getString("language"),
            it.getString("label"),
            it.intOrNull("number"),
            it.getString("mode"),
            it.getString("becomes"),
            it.getString("why"),
        )
    },
    subtitles = title.list("subtitles") {
        SubtitleState(
            it.getBoolean("enabled"),
            it.getString("language"),
            it.getString("label"),
            it.getBoolean("default"),
            it.getBoolean("file"),
            it.intOrNull("number"),
            it.getString("color"),
            it.getString("size"),
            it.getBoolean("drawn"),
            it.getInt("offset_ms"),
            it.getBoolean("on_disc"),
            it.getBoolean("forced"),
            it.getBoolean("forceable"),
            it.getBoolean("keep_styles"),
            it.getBoolean("styled"),
        )
    },
)

fun parseChoices(choices: JSONObject): Choices {
    fun values(name: String) =
        choices.list(name) { Choice(it.getString("key"), it.getString("name")) }
    return Choices(
        templates = choices.list("templates") {
            TemplateChoice(
                it.getString("key"),
                it.getString("name"),
                it.getString("description"),
                it.getBoolean("user"),
                it.getString("file_name"),
            )
        },
        languages = choices.list("languages") { Language(it.getString("code"), it.getString("two")) },
        lists = choices.keys().asSequence()
            .filter { it != "templates" && it != "languages" }
            .associateWith { values(it) },
    )
}

fun parseSimulation(played: JSONObject) = SimulationState(
    screen = played.getString("screen"),
    menuId = played.getString("menu").ifEmpty { null },
    focus = played.getString("focus").ifEmpty { null },
    lines = played.getJSONArray("lines").strings(),
    chapter = played.getInt("chapter"),
    chapters = played.getJSONArray("chapters").let { all ->
        List(all.length()) { index ->
            val span = all.getJSONArray(index)
            span.getDouble(0).toFloat() to span.getDouble(1).toFloat()
        }
    },
    menuEnds = played.getBoolean("ends"),
    message = played.getString("message"),
    problem = played.getString("problem"),
)

fun parseUsage(usage: JSONObject) = UsageState(
    disc = usage.getString("disc"),
    picture = usage.getString("picture"),
    room = usage.getLong("room"),
    sizeBound = if (usage.isNull("size_bound")) null else usage.getLong("size_bound"),
    fraction = if (usage.isNull("fraction")) null else usage.getDouble("fraction"),
    level = usage.getString("level"),
    fitted = usage.getBoolean("fitted"),
    belowFloor = usage.getBoolean("below_floor"),
    problem = usage.getString("problem"),
    lines = usage.getJSONArray("lines").strings(),
)

fun parseCheck(check: JSONObject): CheckState {
    val room = check.optJSONObject("room")
    return CheckState(
        errors = check.getJSONArray("errors").strings(),
        warnings = check.getJSONArray("warnings").strings(),
        sizeBound = if (check.isNull("size_bound")) null else check.getLong("size_bound"),
        free = room?.getLong("free"),
        needed = room?.getLong("needed"),
    )
}
