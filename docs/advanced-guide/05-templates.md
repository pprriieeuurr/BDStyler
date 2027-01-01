# 5. Templates

A template is a ready-made project: its menus are laid out, its buttons lead to titles that wait for their
video — the **slots** —, and its navigation and what happens at the end of each title are set. You bring
the videos.

## BDStyler's templates

They are offered on the **Home** and **New** pages of the **File** view, which the **File** button opens.
Their texts are in the language of the interface. Each one has three **color schemes**; the first one is
its usual look.

| Template | Menus (buttons) | Titles | Color schemes |
|---|---|---|---|
| **Empty project** (`blank`) | Main menu (none) | — | — |
| **Movie** (`movie`) | Main menu (2), Chapters (7) | Movie: 6 chapters | Red, Gold, Midnight blue |
| **Movie and extras** (`movie-bonuses`) | Main menu (3), Chapters (5), Extras (4) | Movie: 4 chapters; Extra 1 to 3, which go back to the extras | Navy, Burgundy, Emerald |
| **Series** (`series`) | Main menu (7) | Episode 1 to 6, each one going back to the menu; **Play all** plays them in a row | Teal, Amber, Purple |
| **Memories** (`memories`) | Main menu (8) | Video 1 to 8 | Coral, Ocean, Summer night |
| **Direct play** (`direct-play`) | Main menu (7) | Movie: 6 chapters; it starts as soon as the disc is put in (**Play when the disc starts** does the same for a title of any project) | Black, White, Slate |
| **Concert** (`concert`) | Main menu (2), Songs (11) | Concert: 10 songs | Neon, Electric, Embers |
| **Wedding** (`wedding`) | Main menu (5) | The ceremony, The reception, The dinner, The party, each one going back to the menu; **Play all** plays them in a row | Ivory, Blush, Sage |
| **Birthday** (`birthday`) | Main menu (4) | The party, The cake, The presents, The messages | Confetti, Blue, Party night |
| **Travel** (`travel`) | Main menu (5) | Stop 1 to 4, each one going back to the menu; **The whole trip** plays them in a row | Sand, Ocean, Forest |
| **Sport** (`sport`) | Main menu (3), Highlights (7) | Match: 6 highlights; Interviews | Stadium, Red, Blue |
| **Show** (`show`) | Main menu (6) | Show: 4 acts; Backstage | Red curtain, Stage blue, Black and gold |
| **Double feature** (`double-feature`) | Main menu (4), Chapters of movie 1 (7), Chapters of movie 2 (7) | Movie 1, Movie 2: 6 chapters each | Velvet, Midnight blue, Black and white |
| **Gallery** (`gallery`) | Main menu (7), Page 2 (7) | Video 1 to 12 | Graphite, Ocean, Paper |
| **Christmas** (`christmas`) | Main menu (4) | Christmas Eve, The presents, The dinner, Best wishes | Fir tree, Snow, Red and gold |
| **Baby** (`baby`) | Main menu (5) | The first days, smiles, steps and birthday, each one going back to the menu; **Play all** plays them in a row | Cloud, Soft pink, Mint |

Everything in them is drawn with the elements of the editor — texts, shapes and buttons on a solid
background —: no picture to carry along, and everything stays editable. The last four templates are new in
2.4.0, and since then the templates use what the editor gained:

* shapes and effects on many of their items (experimental on a player, like the rest of them);
* on the cards of many of them, a **frame of the video** that the card plays (a
  [video thumbnail](../user-guide/en/07-buttons.md#video-thumbnails), **experimental**). When the card's title
  gets its video, the frame is chosen in it: a tenth of the way through, or, for a chapter, a second after the
  chapter starts. It then follows its chapter if you move it, or takes the frame of what the card plays once
  you give it another chapter or video, unless you have chosen the frame yourself;
* a ready-made **[pop-up menu](../user-guide/en/05-videos-and-titles.md#pop-up-menu)** for each of their
  titles (**experimental**), which the Pop-up key of the remote shows over the movie. It follows the videos put
  in the slots, as long as you change nothing in it but its colors, and the outline and shadow of its labels.

Since 2.11.0, the **Play all** of **Series**, **Wedding** and **Baby**, and **The whole trip** of **Travel**,
play their titles [in a row](04-menus-in-depth.md#titles-played-in-a-row). Before, these titles went on to
one another, so that one chosen in the menu played the following ones too; projects made from them earlier
are not changed.

## Slots

A slot is a title without its video, shown with **(to choose)** after its name in the **Titles & videos**
list.

* **Add an empty slot** (a button of the **TITLES & VIDEOS** heading in the left pane; also the right-click
  menu of that heading and of the room beside the titles, the command search and, on a Mac, the **Titles**
  menu) adds one of your own at the end of the list, named after its place (**Video 3** for the third title),
  so that a [template of your own](#your-own-templates) can have more videos than you have. No button of a menu
  leads to it until you give it one, as for any title. One step that **Ctrl+Z** undoes.
* Videos added to the project fill the free slots first, in the order of the project, then become new
  titles. **Choose the video…** on a slot gives it one in particular.
* When a slot gets its video, its name, its end of playback and the buttons that lead to it stay; its
  tracks and chapters come from the video, and its pop-up menu, unless you have changed it, is made from
  them.
* A template whose menu has chapter buttons needs that many chapters: a video without chapters gets that
  many, spread evenly over its length. The chapters of a video are never replaced.
* A slot left empty stops the compilation. **Remove the empty slots** (the button of the **TITLES &
  VIDEOS** heading in the left pane) removes them, with the buttons that lead to them, in one step that
  **Ctrl+Z** undoes: the titles that went on to a removed one go on to what followed it, the disc that
  started on a removed title starts on what that title went on to (where it went nowhere: on the main menu,
  or on the first title that is kept on a disc without menus), the removed titles leave the lists of titles
  played in a row, and the navigation of the menus that lost buttons is computed again. A page of videos, or of
  chapters, that has none of them left, and nothing but buttons to other menus, goes too, with the buttons that
  showed it, unless a menu or a video could no longer be reached without it, or a menu would be left without
  any button. A button that showed such a page and also chooses a sound or subtitle track stays, and shows the
  main menu instead. The pop-up menus, changed or not, lose the buttons that led to what was removed; one left
  without any button is not put on the disc (the checks say so). The chapter pages of a slot that are
  [the disc's menu](04-menus-in-depth.md#chapter-pages-as-the-discs-menu) go whatever happens, and a menu that had
  nothing but buttons to them goes with them (the main menu stays: its buttons then play the first video kept).
* The simulation plays a slot as a movie of a single chapter.

## Applying a template to an open project

Since 2.13.0, the **New** page offers **Apply to open project** for a project that has titles: the project
keeps its videos and takes the menus of the chosen template, in one step that **Ctrl+Z** undoes.

* **What stays**: the name of the project, the settings of the disc, the videos with their tracks,
  subtitles, chapters and encoding choices, the pop-up menus that were edited, and, unless their boxes are
  unticked, the title written on the main menu and its music. The title is the shown text of the main menu
  in the largest letters, unless it follows the name of a video; it is not offered when either main menu
  is a page of chapters, headed by the name of its video. Written in the template's title, it takes smaller
  letters, down to half their size but never down to those of another text of that menu (it stays its
  title when a template is applied again), until the box of that text shows it whole; the box says when
  even that cuts it. The music is offered when the template's main menu has none, or another one. What follows
  the main menu [after its duration](04-menus-in-depth.md#the-end-of-a-menu) (experimental), and that duration,
  stay too, unless it led to what the disc no longer has.
* **What goes**: every menu of the disc, with its background, texts, pictures, buttons, music and end. The box
  names the menus whose music does not come back and, apart, those whose background video does not, and those
  whose end is removed.
* **The slots.** The videos take the slots of the template in the order of the project, or in the order
  chosen in the box. A video beyond them stays on the disc without a button, but for a list of videos played
  one after the other (**Play all**) that holds every slot: it holds the others too. A slot that no video
  takes is removed with its buttons, as by **Remove the empty slots**, and so are the empty slots that the
  project had, which the box names; with **Remove the slots without a video** unticked, those take the
  remaining slots, under their names, and every slot stays: the box says how many of them have no button in
  the menus. Every slot stays as well where removing them would leave no menu at all.
* **Chapters.** A video without chapters gets those that the menus of the template ask for, spread over its
  length, as in a new project, and the box says which videos do. A template shows the chapters that it has
  buttons for: the box says when a video has more.
* **Chapter pages** that BDStyler generated are made again in the style of the template's chapter menu for
  that video (a menu, not the main one, that lists two of its chapters at least and whose other buttons only
  go back), with the same grid, pictures and place of the names. A template with no chapter menu for the
  video has no place for them: they are removed, and the box says so (**Generate the chapter menu** makes
  them again). A video with fewer than two chapters has none.
* The chapter pages that a template of your own has are brought up to the chapters of the video, and take
  its name. For a video with fewer than two chapters they go, the arrows of the other pages leading past
  them, but the first one stays where it is the only way to the video, or where the main menu would be left
  without a button.
* **Navigation.** A video keeps an end of playback that goes to another video or stops. One that went back to
  a menu ends as the slot that it takes does in the template; a video beyond the slots goes to the menu of
  the same name, else the main menu. A disc that started on a video still does; else it starts as the
  template does. A button of a kept pop-up menu that showed a menu which is gone shows the menu of the same
  name, else the main menu.
* **Pop-up menus.** The ready-made ones are made again in the colors of the new menus, in the language that
  they are in, keeping the outline and the shadow of their labels; a template that has pop-up menus gives
  them to the videos that had none, which the box names.

## Names of the videos

A text, or the label of a button, can follow the name of a video (`name_title_id` in the
[project file](../reference/project-file.md#text)): renaming the title rewrites it. In BDStyler's templates,
the heading of the movie and the video buttons do. In the **Properties** tab, **Video name** chooses the video
of a text or a button, or none; another text written by hand detaches it.

The names can be read from a list, a plain text file with one name per line, in the order of the videos of the
project: UTF-8 or UTF-16 (or Windows-1252), at most 64 KiB, names cut at 200 characters. An empty line keeps
the name of its video; the empty lines at the end are left out. The buttons that bore the old name of a video
follow it from then on, and the standard pop-up menus are made again.

* On the **New** page, **Name the videos from a list** applies the list to each project made from a template
  that has videos; BDStyler keeps the path of the file
  ([`names_file`](06-files-and-settings.md#the-configuration-folder)).
* In an open project, **Name the videos from a list…** (the list button of the **TITLES & VIDEOS** heading)
  renames the videos in one step that **Ctrl+Z** undoes.
* [`bdstyler-cli new --names FILE`](07-command-line.md#new-a-project-from-a-template-and-videos).

## Colors

A project made from a template remembers where each color of the template is used (`coloring` in the
project file: the template, its color schemes, and for each color the items and the fields it paints).
**Color palette…** (in the **Style** tab, with nothing selected on the menu) uses it:

* changing a color changes it everywhere it is used, each item keeping its opacity;
* **Color schemes** repaints every menu in another scheme of the template; an item that you painted
  yourself in another color keeps it.

## Your own templates

**Save as template** (in the **File** view) keeps the menus of the project as a template of your own, with
a name and a description. It comes before BDStyler's templates, after **Empty project**, on the **New**
page (and on **Home**, which shows the first ones of that list). Choose it on **New** to **Export…**,
**Rename…** or **Delete…** it; **Import a template…**, on the same page, adds one that someone gave you.
To compose a template from nothing, [add as many empty slots](#slots) as it must offer, and the buttons that
lead to them.

What a template keeps:

* the menus, with their pictures and their music (a looping video background becomes a solid color), their
  guides, the groups of their elements and the effects of these; from 2.2.0, the pictures of the buttons
  too (the one that the three states of a button share, and the one of each state), which are kept in the
  file as any other picture of the template; from 2.8.0, the length of the menu clips, the fades of the music
  and the labels placed apart from their picture;
* the titles, each one as an empty slot with its name and what it plays when it ends; the buttons still
  lead to them, and the texts that show their names still follow them;
* what the disc starts with, and how the colors follow the color schemes of a template;
* of the disc settings, only the resolution of new menus and the look of the subtitles (size, color, outline,
  margin, box and font; a font that another computer lacks is kept, and announced there as missing).

What it does not keep: the videos, the photos of a
[slideshow](02-video-and-audio.md#photo-slideshows-experimental) (its title becomes an empty slot for a
video, without its chapters), the subtitles, the chapters, the
[pop-up menus](04-menus-in-depth.md#pop-up-menus) of the titles (their buttons are the tracks and the
chapters of videos that the template does not have), even the ready-made ones of BDStyler's templates, and
the other settings of the disc.

### Linked pictures and musics

**Save as template** lists the pictures and the musics of the menus, each with a box. A checked file stays
**linked**: a project made from the template — on the **New** page, or with
[`bdstyler-cli new`](07-command-line.md#new-a-project-from-a-template-and-videos) — reads that file itself,
so that what it holds when the disc is compiled is what the disc shows. This is how a thumbnail made anew for
each disc comes into every project without touching the template.

* The boxes are unchecked, but for the files that the template being replaced linked to. A file that is
  already a copy made by BDStyler for a project of a template has no box, unless that template linked to it.
* The template keeps a **copy** of each linked file, as it does for the others. It takes the place of a
  linked file that is missing, unreadable or of another kind, and the window says so (the command line
  stops, unless `--use-copies`). It is also what **Export…** shares.
* The links are not in the `.bdtemplate` file: they are written beside the templates, in the
  `template-links` folder ([Files and settings](06-files-and-settings.md#the-configuration-folder)), so a
  template that is shared carries no path of your computer, and one that you receive carries no link.
  Renaming a template keeps its links; deleting it removes them; and a template file changed otherwise than
  by BDStyler (replaced by hand, for instance) loses them.

### The `.bdtemplate` file

A `.bdtemplate` file is a ZIP archive:

```text
template.json
assets/image1.png
assets/image2.jpg
assets/music1.mp3
```

The pictures are those of the background, of the image elements and of the buttons. A picture used in
several places, by several buttons for instance, is stored once.

`template.json` holds:

```text
{
  "format": "bdstyler-template",
  "format_version": 1,
  "app_version": "2.12.0",
  "name": "My wedding",
  "description": "Our wedding menus, in ivory.",
  "schema_version": 16,
  "project": { … the project, as in a project file … }
}
```

The project inside refers to its pictures and musics as `assets/imageN.ext` and `assets/musicN.ext`. A
template of a later `format_version` is refused, with a message, and so is one whose `schema_version` is
later than the one this BDStyler writes. A template has the schema of the project file: one saved by
the versions after 2.11.0, which give the label of a button an outline and a shadow, is schema 16, whether or
not it uses them, and 2.11.0 and every release before it refuse it. One saved by 2.11.0 is schema 15, whether
or not it uses anything that 2.11.0 added, and 2.10.6 and every release before it refuse it. One saved by
2.8.0 to 2.10.6 is schema 14 (the lengths, the fades and the labels placed
apart are in it, whether or not it has any), and 2.7 and every release before it refuse it. One saved by
2.7.0 is schema 13 (it can link texts to the names of the videos, whether or not it does), and 2.6 and every
release before it refuse it. One saved by 2.6.0 is schema 12, and 2.5.0 and every release before it refuse it.
One saved by 2.4.0 or 2.5.0 is schema 11, although it holds no pop-up menu, and 2.3.0 and every release before
it refuse it. One
saved by 2.3.0 is schema 10 (the shapes of the buttons are in it, whether or not it has any), and 2.2 and
every release before it refuse it. One saved by 2.2 is schema 9 (the pictures of the buttons are in it,
whether or not it has any), and BDStyler 2.1 and the releases before it, and the release candidate
2.2.0rc1, refuse it. One of 2.2.0rc1 is schema 8, which 2.2.0 and later open (it has no pop-up menu: a
template keeps none) and 2.1 and the releases before it refuse. One saved by 2.0 or 2.1 is schema 7 (the
[effects of the elements](04-menus-in-depth.md#the-effects-of-the-elements) are in it), and BDStyler 1.6
and the releases before it, 2.0.0b3 and the earlier betas of 2.0 refuse it. One
of release 1.5 or 1.6 is schema 6, which 1.4 and the releases before it refuse; one of 2.0.0b3 is schema 6
too, and 1.5 and 1.6 read it without its effects. A template of an earlier schema is brought up to date
like a project ([Files and settings](06-files-and-settings.md#the-project-file)).

### On Android

Since 2.11.0, the [Android app](11-android.md) saves, imports and exports templates of your own too, in the
same `.bdtemplate` file.

### Where they are kept

* The templates of the user are in the `templates` folder of the configuration folder
  ([Files and settings](06-files-and-settings.md#the-configuration-folder)), one `.bdtemplate` file each.
* A project made from one of them refers to copies of its pictures and musics, kept in the
  `template-files` folder under names given by their content. Renaming or deleting the template leaves
  those projects whole.

### A template from someone else

A template received from someone else is treated as untrusted:

* nothing in it is run;
* its files are written only where BDStyler chooses, under names that BDStyler checks (`assets/image1.png`
  and the like, never a path of its own);
* each picture must really be a PNG, JPEG, GIF, WebP, BMP or TIFF, and each music a sound file of a known
  kind, whatever its name says: a "music" that was in fact a playlist could make ffmpeg read other files;
* the sizes are limited: 200 entries, 4 MiB for `template.json`, 256 MiB for one file and 512 MiB in all;
  a name of 100 characters and a description of 1,000 at most;
* only the ways of compressing that BDStyler itself writes are read.

A template that breaks one of these rules is refused, and the message says why.

Next: [Files and settings](06-files-and-settings.md).
