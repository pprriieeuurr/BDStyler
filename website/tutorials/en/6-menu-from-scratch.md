+++
title = "A menu from scratch"
summary = "An empty page, a picture, buttons with three states, the arrows of the remote control."
goal = "A menu that you have drawn from the first pixel to the last, with four buttons in a perfect line."
minutes = 30
needs = [
    "BDStyler, [installed](page:download) with ffmpeg",
    "A picture of 1920 × 1080 pixels or more",
    "Four videos",
]
cover = "menu-from-scratch"
+++

Templates save time, but an empty page teaches more. By the end of this tutorial, no part of a menu will be a mystery to you.

## 1. Open an empty project

1. Click **All templates** (if a project is open, click **File** first), choose **Empty project**, then click **Create the project**.
2. Click **Add videos** and choose the four films. They are added in the order of their names: `1 - Spring`, `2 - Summer`, `3 - Autumn`, `4 - Winter`.
3. Save with **Ctrl+S**.

The disc has one menu, and that menu has nothing on it.

## 2. Show the safe areas

Some televisions cut off the edges of the picture. Click **View** at the bottom of the window, then **Safe areas**: two frames appear. Keep the buttons inside the larger one, and the texts inside the smaller one. The frames are only there to help you: they are not on the disc.

## 3. Choose the background

Click **Background**, the last row of the layers on the left. In **Type**, choose **Still image**, then choose your picture with the **…** button.

If its shape is not that of a television, **Scaling** decides: **Fill (crop)** fills the screen and cuts off what does not fit.

## 4. Write the title

1. Press **T**: a text appears in the middle of the menu, selected.
2. Type the title in **Content**, then set its position: **X** 160, **Y** 300, width 1600, height 160.
3. On the **Style** tab, choose a **Size** of 120 and **Centered** as the **Alignment**, and tick **Shadow**.

![The title on the picture, with its size, its alignment and its shadow](menu-from-scratch-title)

The menu measures 1920 × 1080 pixels, and **X** and **Y** are counted from its top left corner. Here, 160 pixels are left on each side: the title is in the middle.

## 5. Lay a dark band behind the buttons

Buttons are easier to read on a plain background.

1. Click **Shape** in the toolbar, then **Rectangle** in the list: a rectangle appears.
2. On the **Properties** tab, give it the whole width: **X** 0, **Y** 760, width 1920, height 200.
3. On the **Style** tab, choose a very dark **Fill**, and lower the opacity of the color to about 70%, so that the picture still shows through. If the color window has an “Alpha channel” instead of an opacity, type 180 there. Set **Corner radius** to 0.
4. Back on the **Properties** tab, tick **Locked**: the mouse can no longer move the band by mistake.

## 6. Make the first button

1. Press **B**: a button appears.
2. Type “Spring” in **Label**, then its position: **X** 140, **Y** 810, width 370, height 100.
3. On the **Style** tab, **Appearance (3 states)** holds the three looks of the button. **Normal** is the button at rest, **Selected** is the one that the viewer is on, and **Activated** is the button at the moment it is pressed.

![The first button on its band, with the colors of its three states](menu-from-scratch-button)

Take your time here: the other buttons will be copies of this one.

## 7. Copy it, and line everything up

1. Press **Ctrl+D**: a copy appears, slightly to the side. Double-click it and type its label, “Summer”. Do it again for “Autumn” and “Winter”.
2. “Winter” is still selected: give it an **X** of 1410. That leaves 140 pixels on the right, as many as on the left of “Spring”. The others can stay where they are.
3. Select the four buttons in the layers on the left: click the first one, then hold **Shift** and click the fourth.
4. Click **Align** in the toolbar, then **Align top**.
5. Click **Align** again, then **Distribute horizontally**: the four buttons are now evenly spaced.

![The list of the Align button, with the four buttons selected](menu-from-scratch-align)

The first and the last buttons do not move sideways: they decide where the line begins and where it ends.

## 8. Say what each button does

Click “Spring”. On the **Properties** tab, under **Actions on activation**, click **+** and choose **Play a title**, then “1 - Spring”. Do the same with the other three.

At the end of each film, the disc goes back to this menu. That is set under **At the end**, on the **Title** tab of each video.

## 9. Set the path of the arrows

1. Open the **Navigation** tab and click **Compute the menu navigation**.
2. Click “Spring”: **Selected when the menu opens** is already ticked, because it is the first button of the menu. To start on another button, click that one and tick the same box.
3. Click **View** at the bottom of the window, then **Navigation links**, to see the path from one button to the next.

![The links between the four buttons](menu-from-scratch-arrows)

**(none)** means that an arrow leads nowhere. That is right here: “Spring” has no button above it, below it, or on its left.

## 10. Try your menu

Press **F5**. “Spring” is highlighted, the arrows go from one season to the next, **Enter** starts a film, and **End** brings you back. Your menu works.

## What's next

- [Several languages](tutorial:languages) adds a menu, and a button that leads to it.
- [Burn without waste](tutorial:test-disc), to see your menu on your television.
- [Menus](guide:06-menus) in the user guide: grid, guides, groups, layers.
