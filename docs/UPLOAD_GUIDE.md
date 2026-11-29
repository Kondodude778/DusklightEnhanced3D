# Uploading this source project

The original local checkout was based on `EstebanPdN/dusklight-3ds`. This
repository is a separate GitHub repository rather than a GitHub fork. The
README credits the upstream projects. The copied source excludes the local
disc image, `zelda.twilight`, saves, logs, build output, and CIA files.

1. In GitHub Desktop, open the cloned repository.
2. Review **Changes**. The changes should be source and
   documentation only. Commit them with a message such as
   `Continue experimental New 3DS port`.
3. Click **Push origin**. Open your repository on GitHub and read the updated README.

Suggested GitHub description:

> Experimental New 3DS Twilight Princess source port based on EstebanPdN/dusklight-3ds. Requires user-provided game data; performance, gyro, and stereo 3D remain in development.

Do not add a GitHub Release or claim a stable frame rate until hardware testing
supports it. The build instructions are in [BUILDING.md](BUILDING.md).
