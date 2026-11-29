# Dusklight 3ds Enhanced (Twilight Princess)

An experimental **New Nintendo 3DS** port of *The Legend of Zelda: Twilight Princess*, based on [EstebanPdN's Dusklight 3DS](https://github.com/EstebanPdN/dusklight-3ds). This is a work in progress, not a finished release.

<p align="center"><a href="https://discord.gg/YJXFtZZeM"><img src="docs/images/discord-official.svg" alt="Join the playtesting Discord" width="166" height="46"></a></p>

## Screenshots

| Gameplay | Bottom screen ui also works now!|
| --- | --- |
| ![Gameplay on the top screen with the Collection interface below](docs/screenshots/TP3DS-reddit-gameplay.png) | ![Gameplay and the Collection interface showing Link](docs/screenshots/TP3DS-reddit-inventory.png) |

## Current development features

- Native New 3DS game executable using the Twilight Princess and Dusklight source.
- Gameplay on the top screen and a Collection interface on the bottom screen.
- Item and equipment preview work on the bottom screen, with touch interaction in development builds.
- Game data loaded from the SD card rather than stored in the CIA.
- 3DS controls, audio and save-system integration under active testing.

## Known limitations

- **Performance is not stable at 20–30 FPS.** Tested Azahar scenes vary widely; some are below 10 FPS. Frame-rate goals are not release claims.
- Gyro aiming and stereoscopic 3D are experimental and have not been confirmed working on hardware.
- Graphics, loading zones, menus and save progression need more testing. Please report reproducible bugs.
- The direct native PICA model renderer is incomplete; current playable builds use a compatibility rendering path.
- In-game mod downloads are not included.

## Game data and installation

This repository does **not** include a disc image, extracted game data, saves or a CIA. Use your own compatible GameCube USA (`GZ2E01`) or PAL (`GZ2P01`) revision 0 disc image and follow [the game-data guide](docs/GAME_DATA.md) to create `zelda.twilight`.

Place the prepared file at `sd:/3ds/tp3ds/zelda.twilight`. Development CIAs are shared separately for testing. The application reads the game data from that SD path. Keep your disc image and prepared bundle out of GitHub.

## Building and testing

See [Building](docs/BUILDING.md), [Testing](docs/TESTING.md) and [Verification status](docs/STATUS.md). The default source build may select the unfinished direct PICA renderer; the playable compatibility target requires `DUSK_PICA_GAME_DRAW=OFF` as described in the building guide.

If you test a build, include your New 3DS model, game region, location, steps to reproduce, and the contents of `sd:/3ds/dusklight/log.txt` with a bug report. Please avoid uploading game data or saves.

## Credits and community

This is a fork of [EstebanPdN/dusklight-3ds](https://github.com/EstebanPdN/dusklight-3ds), which builds on [Dusklight](https://github.com/TwilitRealm/dusklight) and the [Twilight Princess decompilation](https://github.com/zeldaret/tp). See [source provenance](docs/UPSTREAM.md) and the repository's license notices for component credits.

Development has been AI assisted with OpenAI Codex. Code and build claims still require human review and real hardware testing.

Want to help playtest? Join the [playtesting Discord](https://discord.gg/YJXFtZZeM).
