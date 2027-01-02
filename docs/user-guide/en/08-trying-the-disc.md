# 8. Trying your disc on the screen

Before you spend an hour converting videos and a blank disc, try the disc in BDStyler. The **simulation**
plays the menus as a player will: the buttons it highlights first, where each arrow leads, what each
button does, what follows the end of each title, and what the **Top Menu** key does.

## Starting and stopping

Press **F5**, or click **Simulation** at the top of the window. The editor stops editing:
the menu shown becomes a television screen, its default button highlighted. Press **Home** to start from
the main menu, as the **Top Menu** key does. If the editor shows the
[pop-up menu of a title](06-menus.md#the-pop-up-menu-of-a-title), that title plays from its beginning with its
menu open. Press **F5** again, or click **Edit**, to go back to editing.

## The keys

| Key | Remote control key | Does |
|---|---|---|
| ↑ ↓ ← → | arrows | move the highlight between buttons, as the navigation says |
| **Enter**, **Space** | OK | activate the highlighted button: its **Activated** look flashes, then its actions happen |
| **Home** | Top Menu | go back to the main menu, from anywhere |
| **Page Down** | Next | next chapter of the title playing |
| **Page Up** | Previous | previous chapter of the title playing |
| **End** | | in a menu with [something to do at its end](06-menus.md#what-happens-after-a-menu), do it; during a title, jump to its end, to see what follows it (in a [row of titles](07-buttons.md#playing-titles-in-a-row), the next one) |
| **P** | Pop-up | open the pop-up menu of the title playing, over it, or close it |

![The simulation: the first title started from the menu and stopped at its second chapter, with its chapters, the tracks chosen and the keys of the remote control](../../images/simulation.png)

## What you see

* **In a menu**: the menu as it will be burned, with the highlighted button in its **Selected** look.
* **When a title plays**: its name, the chapter playing, and the audio and subtitle tracks that the player
  would use, over a bar of its chapters. In a row of titles, the chapter line also says which one is playing
  ("in a row: title 2 of 6"). The video itself is not shown (nor the photos of a slideshow), and no time
  passes: use **Page Down**, **Page Up** and **End** to move through the title.
* **When its pop-up menu is open**: the menu, over that same screen. The arrows, **Enter** and the mouse act
  on its buttons, and each of them closes it. During a title that has no pop-up menu, **P** does nothing, and
  the status bar says so.
* **The status bar** says what each key did, for example where the end of a title leads.

The simulation follows the disc as BDStyler will write it: the language chosen by a button is kept for
the following titles, a row of titles goes on from one to the next, **Resume playback** takes up the video
that was left, the end of a title leads where its **At the end** says, and the **Top Menu** key works
everywhere.

If the project cannot be made into a disc yet (a slot without a video, for example), the simulation
still runs the menus, and the status bar says what blocks the rest.

## What to check

A good test, before every disc:

1. Every button of every menu can be reached with the arrows, in an order that feels natural.
2. The button highlighted when each menu opens is the one you expect.
3. Each button does what its label says: the right title, the right chapter, the right language.
4. The end of each title leads somewhere sensible (usually back to a menu).
5. **Home** (Top Menu) brings back the main menu from a title and from every menu.
6. The texts are readable and stay inside the safe areas (**View › Safe areas**, in the status bar).
7. During each title that has a pop-up menu, **P** opens it, its buttons do what they say, and one of them
   leads back to the main menu.

The simulation does not play the videos (a [video behind a menu](06-menus.md#a-video-behind-a-menu) shows its
first picture), the music of the menus or the subtitles, and it cannot tell how a given player will behave.
It starts in the menu that is open, so it does not play the title that starts the disc either
([Videos and titles](05-videos-and-titles.md#playback)). Watching the burned disc on your player remains the
final test.

Next: [Making the disc](09-making-the-disc.md).
