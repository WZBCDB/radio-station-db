# WZBC Media Database

A website for browsing and cataloguing WZBC's physical media collection. The record decoder in this repository uses photos, Google Gemini, and Discogs to create a spreadsheet that an administrator can import into the website.

- [If you want to add more records to the website](#if-you-want-to-add-more-records-to-the-website)
- [If you need to redeploy the website](#if-you-need-to-redeploy-the-website)

## If you want to add more records to the website

You need a computer with Python 3.11 or later, internet access, Gemini and Discogs credentials, and an administrator account on the website. Ask a station administrator for the website URL and access. You do **not** need to install or redeploy the website or create a Supabase project to add records.

The workflow is: **put photos in a local folder -> run the decoder -> review the spreadsheet -> import it into the website**. The decoder does not automatically update the website or upload the photos.

### 1. Get the code and install Python dependencies

Clone this repository if you have not already, then run these commands from its root folder:

```bash
git clone https://github.com/WZBCDB/radio-station-db.git
cd radio-station-db
python3 -m venv .venv
source .venv/bin/activate
python -m pip install google-genai requests pandas openpyxl Pillow
```

On Windows, use `python -m venv .venv` and activate it in PowerShell with `.venv\Scripts\Activate.ps1`. On later runs, open a terminal in the repository folder and activate the existing environment again; you do not need to reinstall the packages each time. Run `deactivate` when finished.

### 2. Create and set API credentials

**Gemini API key:**

1. Sign in to [Google AI Studio](https://aistudio.google.com/) and open its [API Keys page](https://aistudio.google.com/apikey).
2. Select a Google Cloud project and create an API key. New users may have a default project. If an existing project is missing, use **Dashboard > Projects > Import projects**, then return to **API Keys**. See Google's [key setup guide](https://aistudio.google.com/docs/api-key) for permissions and troubleshooting.
3. Check that the project can use `gemini-2.5-flash`, the model used by the decoder. Check [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), quota, and billing settings before processing a batch; availability and free-tier limits can change.

**Discogs token:**

1. Sign in or create an account at [Discogs](https://www.discogs.com/).
2. Open account settings, choose **Developers**, and generate a personal access token.

In the terminal you will use to run the decoder, set the two values. Replace the placeholders with your own credentials:

```bash
export GEMINI_API_KEY='your-gemini-api-key'
export DISCOGS_TOKEN='your-discogs-personal-token'
```

In Windows PowerShell, use `$env:GEMINI_API_KEY = 'your-gemini-api-key'` and `$env:DISCOGS_TOKEN = 'your-discogs-personal-token'` instead. Set these variables again in each new terminal session. The decoder does not automatically read the website's `.env.local` file.

Keep both credentials private: do not commit them, share them in screenshots, or send them to others. Shells may save commands containing secrets in their history, so use your shell's private input or history controls as appropriate. Revoke and replace any exposed credential.

Before publishing or displaying Discogs-derived data, review the [Discogs API terms](https://support.discogs.com/hc/en-us/articles/360009334593-API-Terms-of-Use), including attribution and links. The decoder currently discards the Discogs release URL, so this workflow does not automatically provide the release links described in those terms.

### 3. Configure the decoder and add photos

The default paths work relative to `wzbc_records/radio/decode_record.py`, regardless of where you cloned the repository:

- Input: `wzbc_records/radio/records/`
- Output: `wzbc_records/radio/records.xlsx`

Create the `records` folder if it is missing, then copy photos into it using Finder, File Explorer, or a terminal. This is a folder on your computer, not a website or spreadsheet tab. Put images directly in the folder, not in subfolders. Supported extensions are `.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp`, and `.tiff`.

Use one clear photo per spreadsheet row, with the record or sleeve, label, catalog sticker, and handwritten comments visible where possible. Give each photo a unique, stable filename. Process one physical box per batch, because the website assigns one box to each import. The image is sent to Google Gemini, so ensure you have permission to share it.

To change the default input or output location, edit `IMAGE_FOLDER` or `OUTPUT_EXCEL` near the top of the decoder. The default configuration needs no changes. Other LLM providers require code changes; their API keys cannot simply replace the Gemini key.

### 4. Run the decoder and review the spreadsheet

With the Python environment activated, credentials set, and photos in the input folder, run this from the repository root:

```bash
python wzbc_records/radio/decode_record.py
```

The terminal shows progress. Open `wzbc_records/radio/records.xlsx` when it finishes. Its rows have **no header row** and contain these columns:

| Column | Contents |
|--------|----------|
| 1 | Photo filename |
| 2 | Artist |
| 3 | Album/title |
| 4 | Release year |
| 5 | Genre codes |
| 6 | Condition |
| 7 | Comments |

Review every row and correct errors before importing. Gemini can misread photos, Discogs can return the wrong release, and Gemini may guess a missing year. The script can write blank fields or an error after a failed request. The importer skips rows missing an artist or album. Years and comments may contain dashes, and some values have quotation marks; review comments and genre codes before importing. Close the workbook before running the decoder again.

**Repeat runs:** The decoder skips filenames already found in any `.xlsx` file in the output directory and appends new rows to the output workbook. It rewrites that workbook with the seven columns above, so back up manual changes and extra columns elsewhere. For a new box, put only that box's photos in the input folder and set `OUTPUT_EXCEL` to a file in a separate output directory; otherwise filenames from other workbooks in the output directory can be skipped.

To deliberately reprocess the current input folder, run `RERUN_EXISTING_ONCE=1 python wzbc_records/radio/decode_record.py` on macOS/Linux. In PowerShell, set `$env:RERUN_EXISTING_ONCE = '1'`, run the usual command, then remove it with `Remove-Item Env:RERUN_EXISTING_ONCE`. Reprocessing replaces matching rows and can overwrite manual corrections.

### 5. Import the spreadsheet and make photos available

1. Sign in to the website as an admin and open **Bulk Operations** at `/admin/bulk`.
2. Select **Import**, choose the box, and check **This sheet has no header row** before selecting the spreadsheet.
3. Upload `records.xlsx` and map columns 1-7 to `photo_filename`, `artist`, `title`, `year`, `genres`, `condition`, and `notes`, respectively. Choose the default media type, normally vinyl.
4. Review the preview and invalid rows, then import. Rows without an artist, title, or valid media type are skipped; `Very Good` is mapped to `good`.

Importing adds database records but does not sync later spreadsheet edits or upload photos. Reimporting a workbook can create duplicates. To display the photos, either use the website's photo upload controls separately or ask the photo-hosting administrator to upload the images to the website's configured public photo host using the exact spreadsheet filenames. The app uses `NEXT_PUBLIC_PHOTO_BASE_URL` plus the filename to find externally hosted images; the setting must already point to that host or be configured by the website administrator. A filename alone is not an uploaded image.

### Troubleshooting

- **Folder not found or no images:** create the input folder and place supported image files directly inside it; check `IMAGE_FOLDER` if you changed it.
- **Authentication, quota, billing, or model errors:** check both credentials in the terminal running Python and confirm that the Gemini project can access `gemini-2.5-flash` with available quota.
- **All images skipped:** check every `.xlsx` file in the output directory for matching filenames. Use a separate output directory for a new batch, or deliberately reprocess as described above.
- **Cannot write the workbook:** close it in Excel and check the output path and folder permissions.
- **Rows skipped during import:** check the column mapping, default media type, artist, and album; select the no-header option before uploading.

The optional `wzbc_records/process_images.py` resizes, rotates, and compresses JPEGs; its `SOURCE_FOLDERS` must be changed to folders on your computer first. The `rotate_selected*.py` helpers are also specific to previous batches, so inspect their paths and filenames before running them. These helpers are not required for decoding.

## If you need to redeploy the website

This section is for website administrators, not routine record imports. The app uses Next.js, Supabase for its database, authentication, and storage, and can be hosted on Vercel. The repository does not confirm the live URL or hosting account: ask the station administrator for access to the existing Vercel, Supabase, and photo-hosting projects. Vercel's project **Domains** and **Deployments** pages show its configured URLs and deployment history.

### Redeploy an existing Vercel project

1. Confirm you have the correct existing Vercel project and that it is connected to this GitHub repository. Do not create another Supabase project for an existing website.
2. Commit and push the intended website changes to the branch used for deployment. If Git integration is enabled, Vercel normally builds a deployment automatically; otherwise select an existing deployment and use **Redeploy** in the Vercel dashboard. Check the project's branch and deployment settings.
3. Check the Vercel build logs and open the deployment URL. Confirm sign-in, the dashboard, and a record photo work. A redeploy does not itself run database migrations.

The app's Vercel environment needs `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY`; set `NEXT_PUBLIC_PHOTO_BASE_URL` as well if externally hosted photos are used. Obtain values securely from the existing project administrator. Never expose the service role key or commit credentials. Changes to Vercel environment variables require a new deployment to take effect.

### New environment or local website development

Only use these steps when intentionally creating a separate environment or running the website locally. Use Node.js 20.9 or later and npm:

```bash
npm install
cp .env.local.example .env.local
npm run dev
```

Fill `.env.local` with the appropriate environment's Supabase settings and optional photo base URL before starting the server; see `.env.local.example`. Open [http://localhost:3000](http://localhost:3000). Other useful commands are `npm run build`, `npm run start`, and `npm run lint`.

For a **new, empty** Supabase project, run `supabase/migrations/001_schema.sql`, then the remaining schema migrations from `003_box_location.sql` through `012_admin_only_media_edits.sql` in filename order, using only files present. There is no `011`. Skip `002_seed_data.sql` for a real collection; it inserts fake development records and requires a registered user. Do not rerun migrations blindly against the existing database: review its migration history and back up data before making schema changes. An administrator can grant the admin role to the appropriate registered account through Supabase.

The decoder and website have separate credentials: Gemini and Discogs keys belong only in the terminal running the decoder, not in the website's public environment variables.