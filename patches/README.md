# Analog Dessert Presets for Oscillato

The official preset library for **Oscillato** by [Analog Dessert](https://analogdessert.com).

## Subscribe in Oscillato

Oscillato asks if you want to turn on the official library the first time you open the Preset Browser.

To add it later—or add it on another computer—open **Manage Libraries** in Oscillato and paste:

```
github.com/analogdessert/oscillato/patches
```

## Share Your Own Presets

You can share Oscillato presets as a single `.zip` pack or host a live auto-updating library on GitHub with no terminal or coding tools required:

1. In Oscillato's Preset Browser, click **Select**, check the presets you want to share, and click **Export .zip…**.
2. To share directly, send the `.zip` file to other Oscillato users—they can drag and drop it onto Oscillato's Preset Browser or click **Import Pack…**.
3. To host a live GitHub library that updates subscribers automatically, create a public GitHub repository with `tools/build_feed.py` and `.github/workflows/build-feed.yml`, unzip your exported pack (`pack.json` + `presets/`), and upload the files via **Add file → Upload files → Commit changes**.
4. Wait ~20 seconds for the **Build Preset Feed** GitHub Action to finish, then share your repository link (`github.com/your-name/your-repo`) with anyone using Oscillato.

Whenever you upload new or updated `.oscillato` presets into `presets/`, the built-in GitHub Action updates your preset feed and downloadable pack `.zip` automatically.
