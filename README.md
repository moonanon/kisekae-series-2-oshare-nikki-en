# Kisekae Series 2: Oshare Nikki, English Translation

This is an English translation of *Kisekae Series 2: Oshare Nikki* (roughly "Dress-Up Series 2: Fashion Diary").

This repository holds the translation's source: the build tools, the patch code and the English script
(`src/text/script-en.tsv`). It does not contain the game. BPS patches are available in
[releases](https://github.com/moonanon/kisekae-series-2-oshare-nikki-en/releases).

The text is a **Persona-style localization** with honorifics: the setting remains Japan, names are kept in western order
(Yuta Akashi, Reika Kisaragi), and -san, -kun, -chan, -senpai and the like stay. It is a localization, not a word-for-word
translation: natural English, each character's own voice (Reika's "Ohohoho!", Miyuki talking about herself in the third
person, Ginji's stagey flourishes), keeping the meaning, jokes and tone of the Japanese. Puns and sayings are adapted
so they work in English.

**Status: v1.2.1.** The whole script is translated and inserted, with a variable-width font in dialogue. The
menus, name entry, schedule, status, shops, closet, phone, location menu, item names and the title logo are in English.

# About the Game

[*Majokko Mari-chan no Kisekae Monogatari*](https://github.com/moonanon/majokko-mari-chan-no-kisekae-monogatari-en) spawned a sequel, *Kisekae Series 2: Oshare Nikki*, in what became an
unfortunately short-lived *Kisekae* ("dress-up") series from Victor Interactive Software (the company behind the *Bokujou
Monogatari* games). This is an English translation of *Kisekae Series 2: Oshare Nikki* ("Fashion Diary"). The series is
made of dress-up life sims, released for the Game Boy Color and Game Boy Advance from 1999 to 2003.

You play a girl in her last year of high school, Ruri, who has just moved to a new town because of her
father's job, and starts at a new school. Her mother is a fashion designer, and fashion is what Ruri is good at.
Over the year she makes friends and meets boys, shops, changes outfits and makeup, works part-time jobs, goes on outings
and dates, and keeps a fashion diary, until graduation. It is a light, gentle, dress-up-flavoured life sim with many scenes
and eleven endings.

*Oshare Nikki* is a big step up from the first game. It borrows more from JRPGs and *Tokimeki Memorial*-style dating sims,
and its design answers the previous game's problems. Most notably, putting the heroine in school fills what could be
criticized as aimless dead space in the previous game, and there's a better sense of exploration when you do have free time,
as opposed to the previous game mainly being running into random buildings on a map to raise stats. There is a timetable and 
schedule, clubs, classmates and people to date, and the buildings you can enter are now marked out on the map. Japanese write-ups
on the game also call it a step up from the first game, mentioning its makeup, accessories and other new features that round out 
the game.

## Notes

**The Kisekae series.** All by Victor Interactive Software, which Marvelous acquired in 2003, so the later games carry the
Marvelous name.
- *Majokko Mari-chan no Kisekae Monogatari* (GBC, 1999). The first game, about a young witch learning style in the human world.
  [English translation](https://github.com/moonanon/majokko-mari-chan-no-kisekae-monogatari-en).
- *Kisekae Series 3: Kisekae Hamster* (GBC, December 2001). A sequel starring a cast of hamsters.
- *Shin Kisekae Monogatari* ("New Kisekae Story", GBA, 5 September 2003, Marvelous). A sequel to Mari-chan's game.
- *Licca-chan no Oshare Nikki* ("Licca-chan's Fashion Diary", GBA, 26 March 2004, Marvelous Interactive, made with Takara).
  It is not called a *Kisekae* game, but it is a dress-up adventure from the same company built on much of the same formula.

## How to play

**The year.** The calendar runs from April by month and week, with a time of day (the Status screen shows the season, the
date, the time of day, your money, how many clothes and patterns you own and your current Style Points). The Start menu has
**Status, Schedule, Phone, Compact, Outfits, Items and Save** (two save files). The Schedule is a weekly planner with a slot for
each day. Your bedroom is where the day starts; the door leads out to town.

**Out and about.** The location menu lists places to go (the school library, the sports ground, the tennis court and more), and the
people you meet depend on where you go, the day and the time of day.

**Clothes and looks.** Shops sell clothes, shoes, hats, accessories and makeup, and you can put your own patterns on
clothes. The closet changes your outfit,
the compact is for makeup, and many characters comment on what you are wearing, your hairstyle and your makeup, so outfits matter. 
Style Points track how well you are doing.

**Money.** Part-time jobs pay by the hour (the posted jobs include a convenience store, a cake shop and a family restaurant, and
there are boutique, model and idol jobs). Clothes are the main expense.

**People.** A neighbour, a street musician, a track star, a junior idol, a drama scriptwriter, a literary-club girl, a manga-club
girl, a boutique girl, a tennis-club heiress, and a boy writing from a hospital by mail. Each has their own events, outings and
dates, and the year ends with graduation and an ending that depends on whom you grew close to (the script has romantic endings and
friendship endings).

**Tips.**
- Save often (Start menu, Save); there are two files.
- Visit different places at different times; many scenes only appear on certain days or times of day.
- Text your friends.

A longer, spoiler-heavy guide with every shop's prices, the friends and the endings is in [`GUIDE.md`](GUIDE.md).

## Screenshots

| | | | |
| --- | --- | --- | --- |
| ![Title](docs/screenshots/title.png) | ![Name entry](docs/screenshots/name-entry.png) | ![The bedroom](docs/screenshots/bedroom.png) | ![Breakfast with Mom](docs/screenshots/breakfast.png) |
| ![Outfit screen](docs/screenshots/outfit.png) | ![Menu](docs/screenshots/menu.png) | ![Status](docs/screenshots/status.png) | ![Schedule](docs/screenshots/schedule.png) |

### A few lines

> **Mom:** That new uniform looks great on you.

> **Reika:** "Here she comes"? How rude! I'm hardly a ghost. Although, if there were a ghost this beautiful, I'd love to meet her.

> **Shunsuke:** Senpai! The fan club is chasing me! Help!

> **Miyuki:** Yeah... Well, Miyuki was told she's a little childish. So Miyuki wants to look more grown-up.

> **Ginji:** I'm looking into a certain mystery right now. Sorry, another time.

## Applying the patch

You'll need your own dump of the game (a `.gbc` of 2,097,152 bytes, md5 `d01e66fa8d96d2c6b1fd029856d7c14b`) and a BPS patcher like [Flips](https://github.com/Alcaro/Flips). Grab the
`.bps` file from the [latest release](https://github.com/moonanon/kisekae-series-2-oshare-nikki-en/releases/latest), open it in Flips, pick your
dump, and it'll save a patched copy that's ready to play. If Flips says the patch isn't intended for your file, you've got a
different version of the game or a bad dump.

There are two patches and you just need the one: `oshare-nikki-en` is the regular translation, and `oshare-nikki-en-hair`
is the same thing, except her hair stays one color instead of changing from picture to picture (see
[Hair consistency](#hair-consistency)).

## Requirements

- Python 3.10 or later and the packages in [`requirements.txt`](requirements.txt): `pip install -r requirements.txt`
- A dump of *Kisekae Series 2: Oshare Nikki* (Japanese, Game Boy Color) as a `.gbc` ROM, 2,097,152 bytes, md5
  `d01e66fa8d96d2c6b1fd029856d7c14b`.
- Mesen 2 for the headless driver (optional; see `tools/emu/README.md`).

## Building

Copy the ROM into `roms/`, keeping its original name, then run:

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python tools/build.py

The build inserts the English script from `src/text/script-en.tsv` and writes the English ROM to `build/oshare-en.gbc`.
It stops with a message if the ROM is missing or is not the dump above.

## Optional patches

### No repeated strangers

On weekends, there are invisible triggers on the map where someone stops you in the street. Some of these people share gameplay
tips or shop information, and others run an internal check against your outfit. If you pass the check, they'll compliment you. If you
fail it, most of them just say that they thought you were someone they know. This gets annoying quickly, because they all come back
every weekend. With the optional patch, those people don't stop you at all if you'd fail the fashion check, and the tips and compliments
only play once per game.

    .venv/bin/python tools/build.py --qol no-repeats

It writes `build/oshare-en-no-repeats.gbc`. You can add `--qol heroine-hair` to get both in one ROM.

### Hair consistency

In the original game the heroine's hair changes colour from picture to picture: pink-red in the text-box face, red on the
walking sprite, a warmer brown in the makeup compact, and brown on the standing sprite. This option gives her the same hair
color as the standing sprite's brown, including her eyebrows and lashes in the text box. Her lips stay as they were, but for a few corner pixels in two rarer
expressions.

    .venv/bin/python tools/build.py --qol heroine-hair

It writes a second ROM, `build/oshare-en-hair.gbc`; the normal build is unchanged. The walking sprite draws her hair and
dress in one colour, so her dress turns brown there too.

| | Original colours | With the patch |
| --- | --- | --- |
| Text box | ![Bedroom, original](docs/screenshots/hair-bedroom-before.png) | ![Bedroom, patched](docs/screenshots/hair-bedroom-after.png) |
| With other people | ![Breakfast, original](docs/screenshots/hair-breakfast-before.png) | ![Breakfast, patched](docs/screenshots/hair-breakfast-after.png) |
| Compact | ![Compact, original](docs/screenshots/hair-compact-before.png) | ![Compact, patched](docs/screenshots/hair-compact-after.png) |
| Walking sprite | ![Room, original](docs/screenshots/hair-room-before.png) | ![Room, patched](docs/screenshots/hair-room-after.png) |

## Known issues

- In the shop, Items and Outfits lists, names sit level with the top half of their icon, as in the original.
- The Park menu title and the "Game Boy Color only" notice for older Game Boys are new in v1.1 and were not yet seen in play.
- About 160 lines, mostly short labels, are drawn in windows the layout check cannot place; it holds them to the narrowest text box.

*Kisekae Series 2: Oshare Nikki* © 2001 Victor Interactive Software. This is an unofficial, non-commercial fan translation,
not affiliated with or endorsed by the rights holders. Never distribute the ROM, original or patched.
