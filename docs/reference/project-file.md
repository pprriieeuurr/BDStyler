# The project file

A `.bdstyler` file is JSON in UTF-8. This page describes each of its fields, as BDStyler writes them
(schema 5). How the file is saved, read, brought up to date and moved is in
[Files and settings](../advanced-guide/06-files-and-settings.md).

Conventions:

* **Reading is tolerant**: a field left out takes the default value given here; a field that BDStyler does
  not know is ignored. A field of the wrong type stops the opening, with its path in the message.
* **Identifiers** (`id`, and the fields that end in `_id`) are 32 hexadecimal characters, unique in the
  project. **Colors** are `#RRGGBBAA` strings: red, green, blue and opacity (`FF` opaque, `00`
  transparent). **Times** are in milliseconds. **Positions and sizes** are in pixels of the menu
  (1920 × 1080). **Languages** are ISO 639-2 codes (`fre`, `eng`, `ger`…; `und` when unknown).
* **Paths** are written with `/`, relative to the folder of the project when the file is in it or below
  it, full otherwise.

Changing the file by hand is for what the interface does not show yet; keep a copy first.

## The envelope

| Field | Type | Meaning |
|---|---|---|
| `format` | text | always `"bdstyler-project"` |
| `schema_version` | integer | `5`. An older file is brought up to date when it opens; a newer one is refused |
| `app_version` | text | the version of BDStyler that saved it |
| `saved_in` | text | the folder the project was saved in, to find its files again after a move |
| `project` | object | the project, below |

## project

| Field | Type | Default | Meaning |
|---|---|---|---|
| `name` | text | `"Nouveau projet"` | the name of the project, shown in the window |
| `disc` | [disc](#disc) | | the settings of the disc |
| `titles` | list of [titles](#title) | `[]` | the titles, in their order on the disc: title 1 first |
| `menus` | list of [menus](#menu) | `[]` | the menus |
| `top_menu_id` | id or `null` | `null` | the **main menu**: the one shown at the start, at the end of a title, and by the **Top Menu** key; `null`: the first menu |
| `first_play` | [action](#action) | `{"kind": "jump_menu"}` | what the disc does when it is put in: the main menu by default, or a title |
| `coloring` | [coloring](#coloring) or `null` | `null` | the colors of the template the project was made from |

## disc

| Field | Type | Default | Meaning |
|---|---|---|---|
| `volume_label` | text | `"BDSTYLER"` | the name a computer shows for the disc; A–Z, 0–9 and `_`, 32 characters at most (other characters are replaced when compiling) |
| `frame_rate` | `{"numerator", "denominator"}` | `24000/1001` | the frame rate of the disc: `24000/1001` (23.976), `25/1` or `30000/1001` (29.97) |
| `menu_resolution` | `"1920x1080"`, `"1280x720"` | `"1920x1080"` | the size of new menus; only `"1920x1080"` can be burned |
| `disc_type` | `"bd25"`, `"bd50"` | `"bd25"` | the disc the project is burned on |
| `video_quality` | `"standard"`, `"high"`, `"fit"` | `"standard"` | constant quality CRF 19, constant quality CRF 17, or the average rate that fills the disc |
| `subtitle_size` | `"small"`, `"normal"`, `"large"` | `"normal"` | the height of the letters of subtitles drawn from a text: 4, 5 or 6 % of the picture |
| `subtitle_color` | `"white"`, `"yellow"` | `"white"` | their color; the outline stays black |

## title

| Field | Type | Default | Meaning |
|---|---|---|---|
| `id` | id | | |
| `name` | text | `"Titre"` | its name in BDStyler; the disc does not show it |
| `source_path` | path or `null` | `null` | the video; `null` for an empty slot of a template |
| `media` | [media](#media) or `null` | `null` | what the analysis of the video found; `null` until the video is analyzed |
| `chapters` | list of [chapters](#chapter) | `[]` | the chapters; the disc always has one at 0 |
| `audio_tracks` | list of [audio tracks](#audio-track) | `[]` | the audio tracks of the video, in their order on the disc |
| `subtitle_tracks` | list of [subtitle tracks](#subtitle-track) | `[]` | the subtitle tracks, in their order on the disc |
| `encoding` | `"auto"`, `"remux"`, `"transcode"` | `"auto"` | `auto`: the video encoded, a compliant AC-3 sound copied, the rest encoded; `remux`: the video copied as is when it can go onto the disc (experimental); `transcode`: the video always encoded, even when compliant |
| `end_action` | [action](#action) | `{"kind": "jump_menu"}` | what happens at the end of the title: back to the main menu by default |

### chapter

| Field | Type | Default | Meaning |
|---|---|---|---|
| `time_ms` | integer | `0` | where it starts |
| `name` | text | `""` | its name in BDStyler and in the menus of chapters; the disc does not show it |

### audio track

| Field | Type | Default | Meaning |
|---|---|---|---|
| `stream_index` | integer | required | the number of the stream in the video, as ffprobe counts them (the video is usually 0) |
| `enabled` | true / false | `true` | `false`: left out of the disc |
| `language` | text | `"und"` | its language, ISO 639-2 |
| `label` | text | `""` | its description in BDStyler |
| `default` | true / false | `false` | the track played at the start |

### subtitle track

Either a stream of the video (`stream_index`) or an SRT file (`path`), never both.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `stream_index` | integer or `null` | `null` | the number of the stream in the video, as ffprobe counts them |
| `path` | path or `null` | `null` | an SRT file |
| `enabled` | true / false | `true` | `false`: left out of the disc |
| `language` | text | `"und"` | its language, ISO 639-2 |
| `label` | text | `""` | its description in BDStyler |
| `default` | true / false | `false` | shown as soon as the title starts ("at start"); one per title at most; with none, the title starts without subtitles |

### media

The analysis of the video by ffprobe, kept so that the project opens without analyzing its videos again.
**Analyze again** writes it anew; there is no reason to change it by hand.

| Field | Meaning |
|---|---|
| `path` | the file analyzed |
| `container`, `duration_ms`, `size_bytes` | its format, its length, its size in bytes |
| `video` | `index`, `codec`, `profile`, `level`, `width`, `height`, `frame_rate`, `scan_type` (`"progressive"` or `"interlaced"`), `bit_rate`, `pixel_format`, `display_aspect_ratio`, `duration_ms` |
| `audio` | for each audio stream: `index`, `codec`, `channels`, `sample_rate`, `bit_rate`, `language`, `title`, `profile` |
| `subtitles` | for each subtitle stream: `index`, `codec`, `language`, `title`, `forced` |
| `chapters` | the chapters of the file: `time_ms`, `title` |

## menu

| Field | Type | Default | Meaning |
|---|---|---|---|
| `id` | id | | |
| `name` | text | `"Menu"` | its name in BDStyler; the disc does not show it |
| `resolution` | `"1920x1080"`, `"1280x720"` | `"1920x1080"` | only `"1920x1080"` can be burned |
| `background` | [background](#background) | a dark color | |
| `music` | `{"path", "duration_ms"}` or `null` | `null` | a sound file played again and again while the menu is shown (experimental); `duration_ms`: its length, from its analysis |
| `elements` | list of [elements](#elements) | `[]` | what the menu holds, from the back to the front: the last one is drawn over the others |
| `default_button_id` | id or `null` | `null` | the button selected when the menu shows up; `null`: the first visible button |
| `guides` | list of [guides](#guides) | `[]` | the guides of the editor, in the order they were drawn (schema 4) |

### guides

The lines that the editor shows over a menu when its rulers are on, and that the elements snap to when they
are moved. They help to place things and nothing more: a guide is not burned on the disc and changes nothing
in the pictures of the menu.

| Field | Type | Meaning |
|---|---|---|
| `orientation` | `"vertical"`, `"horizontal"` | a vertical guide is a vertical line, a horizontal one a horizontal line |
| `position` | integer | the `x` of a vertical guide, the `y` of a horizontal one, in pixels from the top left corner of the menu; from -1,000,000 to 1,000,000 |

A guide outside the menu (a guide at 5000 in a menu of 1920 × 1080, for instance) is kept as it is: the editor
neither shows it nor snaps to it.

### background

| Field | Type | Default | Meaning |
|---|---|---|---|
| `kind` | `"color"`, `"image"`, `"video"` | `"color"` | a video background is not burned yet: its color is used |
| `color` | color | `"#0B1220FF"` | |
| `image_path` | path or `null` | `null` | |
| `video_path` | path or `null` | `null` | |
| `fit` | `"stretch"`, `"cover"`, `"contain"` | `"cover"` | how the picture fills the menu: distorted to fill it, filling it and cropped, or whole with margins |

## elements

Every element has a `kind` — `"text"`, `"image"`, `"shape"` or `"button"` — and these fields:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `id` | id | | |
| `name` | text | `""` | its name in the editor |
| `rect` | `{"x", "y", "width", "height"}` | | its place and size; `x` and `y` are its top left corner, from the top left corner of the menu |
| `visible` | true / false | `true` | `false`: neither shown in the editor nor burned |
| `locked` | true / false | `false` | `true`: it cannot be moved or resized |
| `group_id` | text or `null` | `null` | the elements of a menu that have the same value are **grouped**: the editor selects and moves them together (schema 4). A value that only one element has means nothing: that element is not grouped. A group is not burned on the disc |

### text

| Field | Type | Default | Meaning |
|---|---|---|---|
| `text` | text | `"Texte"` | `\n` starts a new line |
| `font` | [font](#font) | Arial, 48 | |
| `color` | color | `"#FFFFFFFF"` | |
| `align` | `"left"`, `"center"`, `"right"` | `"left"` | |
| `outline_color` | color | `"#000000FF"` | the color of the outline around its letters (schema 5) |
| `outline_width` | integer | `0` | how wide that outline is around each letter, in pixels, from 0 to 100; `0`: no outline (schema 5) |
| `shadow` | true / false | `false` | `true`: a [shadow](#shadow) is drawn under the text (schema 5) |
| `shadow_color`, `shadow_dx`, `shadow_dy`, `shadow_blur` | | | the [shadow](#shadow) (schema 5) |

The outline is drawn under the letters, which are drawn over it as without it: a text whose `color` is not
opaque shows its outline through.

### image

| Field | Type | Default | Meaning |
|---|---|---|---|
| `path` | path or `null` | `null` | the picture |
| `fit` | `"stretch"`, `"cover"`, `"contain"` | `"contain"` | as for the background |
| `opacity` | integer | `100` | how opaque the picture is, in percent, from 0 to 100: `100` as the file is, `0` not drawn at all (schema 5). The marker drawn in place of a picture that cannot be found is always opaque |

### shape

| Field | Type | Default | Meaning |
|---|---|---|---|
| `shape` | `"rectangle"`, `"ellipse"`, `"triangle"`, `"diamond"`, `"pentagon"`, `"hexagon"`, `"octagon"`, `"star"`, `"heart"`, `"arrow"`, `"chevron"`, `"parallelogram"`, `"cross"`, `"banner"`, `"speech_bubble"` | `"rectangle"` | |
| `fill` | color | `"#3B82F6CC"` | |
| `stroke_color` | color | `"#00000000"` | the color of its outline |
| `stroke_width` | integer | `0` | the thickness of its outline; `0`: none |
| `corner_radius` | integer | `0` | rounded corners, for `"rectangle"` and `"speech_bubble"` |
| `rotation` | integer | `0` | how far the shape is turned about the centre of its `rect`, in degrees, clockwise, from 0 to 359 (schema 5; before: `0`, `90`, `180` or `270`). See [below](#a-turned-shape) |
| `gradient` | true / false | `false` | `true`: the inside of the shape goes from `fill` to `gradient_color` (schema 5) |
| `gradient_color` | color | `"#1E3A8ACC"` | the color at the end of the gradient (schema 5) |
| `gradient_angle` | integer | `90` | the direction of the gradient, in degrees, clockwise, from 0 to 359: `0` from left to right, `90` from top to bottom (schema 5). It is counted from the shape: the gradient turns with it |
| `shadow` | true / false | `false` | `true`: a [shadow](#shadow) is drawn under the shape (schema 5) |
| `shadow_color`, `shadow_dx`, `shadow_dy`, `shadow_blur` | | | the [shadow](#shadow) (schema 5) |

The gradient fills the inside of the shape only: its outline keeps `stroke_color`. It runs across the whole
box of the shape, from the corner where it starts to the opposite one, and the two colors are mixed with
their opacity: a gradient to a transparent color fades out.

#### a turned shape

A shape is made in its `rect`, as if it were not turned, then turned as a whole about the centre of that
`rect`. The `rect` itself does not turn: a turned shape may go beyond it, and what goes beyond the menu is
not drawn.

A shape turned by `90` or `270` covers the box that its `rect` becomes when it is turned with it: `width`
and `height` exchanged, its corner at `x + (width - height) // 2` and `y + (height - width) // 2` (`//`
rounds down: the box stays on whole pixels, and its centre moves by half a pixel when the two sides differ
by an odd number). **That box is the one by which the shape is placed**: the editor keeps it inside the
menu, snaps it, aligns it and shows its frame. At any other angle, and for every other element, the box
that places an element is its `rect`. A shadow, the outline of a text and the points of a shape turned by
another angle never count: they are cut at the edge of the menu.

The [check of the frame](checks.md#menus) asks that the `rect` of a text, of an image and of a button be
inside the menu. A shape may go beyond the menu: what is beyond is cut on the disc (the desktop editor
shows it around the menu). A shape is refused only when it is wholly outside: when neither its `rect`
nor the box above (the one that its `rect` becomes at a quarter turn) has a pixel in the menu, and two
boxes that only share an edge have none in common. The check does not read the `rotation` of a shape:
turning it never changes the answer. A shape that passes may therefore show nothing on the disc: it is
drawn where its `rotation` puts it, which may be wholly beyond the menu while one of the two boxes still
has a pixel in it.

Up to schema 4, a shape turned by `90` or `270` was made in the turned box and laid in its `rect`, and a
rectangle or an ellipse ignored its `rotation`. When such a file opens, each shape turned by a quarter
gets the `rect` that draws the same picture (the box above, worked out the other way), and a rectangle or
an ellipse a `rotation` of `0`.

#### shadow

The same fields for a text and for a shape, all of schema 5:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `shadow` | true / false | `false` | `true`: the shadow is drawn |
| `shadow_color` | color | `"#00000099"` | its color; its opacity makes it lighter |
| `shadow_dx` | integer | `4` | how far it is moved to the right, in pixels, from -500 to 500; negative: to the left |
| `shadow_dy` | integer | `4` | how far it is moved down, from -500 to 500; negative: up |
| `shadow_blur` | integer | `6` | over how many pixels its edge is blurred, from 0 to 100; `0`: a sharp edge |

The shadow has the outline of what casts it: the letters of a text, with their outline when it has one; a
shape, its stroke included, as it is turned. It is drawn under the element, and shows through an element
that is not opaque.

The fields of an effect that is switched off (`shadow` or `gradient` at `false`, an `outline_width` of `0`)
are kept as they are and draw nothing. The interface offers narrower ranges than the file accepts: an
outline of 50 pixels, offsets of 200, a blur of 50.

### button

| Field | Type | Default | Meaning |
|---|---|---|---|
| `label` | text | `"Bouton"` | its text |
| `font` | [font](#font) | Arial, 40, bold | |
| `style` | [button style](#button-style) | | how it looks in its three states |
| `navigation` | `{"up", "down", "left", "right"}` | all `null` | the id of the button that each arrow of the remote goes to, in the same menu; `null`: the arrow does nothing |
| `actions` | list of [actions](#action) | `[]` | what it does when activated: track choices, then one destination (only the first destination is kept) |
| `thumbnail_title_id` | id or `null` | `null` | a title whose picture the button shows; BDStyler 1.0 draws a play sign in its place |
| `thumbnail_time_ms` | integer | `0` | the moment of that title to show |

#### button style

| Field | Type | Meaning |
|---|---|---|
| `normal`, `selected`, `activated` | state style | the button at rest, when the remote is on it, and for a moment when it is pressed. Each: `fill` (color), `border_color` (color), `border_width` (integer), `text_color` (color) |
| `corner_radius` | integer | rounded corners, `12` by default |

#### font

| Field | Type | Default | Meaning |
|---|---|---|---|
| `family` | text | `"Arial"` | a font of the computer; another is used if it is missing (on Android, Liberation Sans always) |
| `size` | integer | `48` (a text), `40` (a button) | in pixels of the menu |
| `bold`, `italic` | true / false | `false` (bold `true` for a button) | |

## action

| `kind` | Does | Fields used |
|---|---|---|
| `"none"` | nothing | |
| `"jump_title"` | plays a title from its start | `title_id` |
| `"play_chapter"` | plays a title from a chapter | `title_id`, `chapter_number` (1 = the first) |
| `"jump_menu"` | shows a menu | `menu_id`; `null`: the main menu |
| `"set_audio"` | chooses the audio track, by its number on the disc | `stream_number` (1 = the first) |
| `"set_subtitle"` | chooses the subtitles, by their number on the disc | `stream_number` (1 = the first); `null`: subtitles off |

Every action has the five fields; those its kind does not use keep their defaults: `title_id` and `menu_id`
`null`, `chapter_number` `1`, `stream_number` `null`. A track choice alone makes sense only on a button:
at the end of a title or at the start of the disc, an action must go somewhere.

## coloring

Written for a project made from a template: how its colors change from one color scheme of the template to
another. An element whose color was changed by hand keeps its color.

| Field | Type | Meaning |
|---|---|---|
| `template` | text | the template, `"movie"` for instance |
| `variants` | list of texts | its color schemes |
| `slots` | list | one per color of the template: `colors` (its color in each scheme, in the order of `variants`), `current` (its color now) and `uses` (what it paints: `"id:field"`, such as `"…:background.color"` or `"…:style.selected.fill"`) |

## An example

A menu of the "Movie" template, with one of its buttons; the other elements are left out:

```json
{
  "format": "bdstyler-project",
  "schema_version": 5,
  "app_version": "1.2.1",
  "saved_in": "C:/Movies/Summer Holiday",
  "project": {
    "name": "Summer Holiday",
    "disc": {
      "volume_label": "SUMMER_HOLIDAY",
      "frame_rate": { "numerator": 24000, "denominator": 1001 },
      "menu_resolution": "1920x1080",
      "disc_type": "bd25",
      "video_quality": "standard",
      "subtitle_size": "normal",
      "subtitle_color": "white"
    },
    "titles": [
      {
        "id": "191a5292a5f94009b7af22173d5260e5",
        "name": "Movie",
        "source_path": "videos/beach.mp4",
        "chapters": [
          { "time_ms": 0, "name": "Chapter 1" },
          { "time_ms": 5000, "name": "Chapter 2" }
        ],
        "audio_tracks": [
          { "stream_index": 1, "enabled": true, "language": "eng", "label": "AAC stereo", "default": true }
        ],
        "subtitle_tracks": [],
        "encoding": "auto",
        "end_action": { "kind": "jump_menu", "title_id": null, "menu_id": null, "chapter_number": 1, "stream_number": null }
      }
    ],
    "menus": [
      {
        "id": "d0d357d87baa4b01b08f35175ff08c84",
        "name": "Main menu",
        "resolution": "1920x1080",
        "background": { "kind": "color", "color": "#0B0B10FF", "image_path": null, "video_path": null, "fit": "cover" },
        "music": null,
        "elements": [
          {
            "kind": "button",
            "id": "2516edbd87374a739a4a473aff561718",
            "name": "",
            "rect": { "x": 760, "y": 650, "width": 400, "height": 96 },
            "visible": true,
            "locked": false,
            "group_id": null,
            "label": "Play",
            "font": { "family": "Arial", "size": 44, "bold": true, "italic": false },
            "style": {
              "normal": { "fill": "#FFFFFF0F", "border_color": "#FFFFFF40", "border_width": 2, "text_color": "#E5E5E5FF" },
              "selected": { "fill": "#C0262DFF", "border_color": "#C0262DFF", "border_width": 2, "text_color": "#FFFFFFFF" },
              "activated": { "fill": "#F2F2F2FF", "border_color": "#F2F2F2FF", "border_width": 2, "text_color": "#0B0B10FF" },
              "corner_radius": 8
            },
            "navigation": { "up": null, "down": null, "left": null, "right": null },
            "actions": [
              { "kind": "jump_title", "title_id": "191a5292a5f94009b7af22173d5260e5", "menu_id": null, "chapter_number": 1, "stream_number": null }
            ],
            "thumbnail_title_id": null,
            "thumbnail_time_ms": 0
          }
        ],
        "default_button_id": "2516edbd87374a739a4a473aff561718",
        "guides": [
          { "orientation": "vertical", "position": 960 },
          { "orientation": "horizontal", "position": 540 }
        ]
      }
    ],
    "top_menu_id": "d0d357d87baa4b01b08f35175ff08c84",
    "first_play": { "kind": "jump_menu", "title_id": null, "menu_id": null, "chapter_number": 1, "stream_number": null },
    "coloring": null
  }
}
```

The `media` of the title is left out: it is written at the first analysis.
