# Portfolio engine

Add or update a project by uploading a folder to GitHub. No coding, no prompts.

## Add a new project (on github.com)

1. Open the repo → **projects** folder → **Add file → Upload files**.
2. Drag in **one folder** named after the project (for example `Wiigital Studios`). Put in it:
   - the **images** (JPG or PNG, under 25 MB each, which is GitHub's upload limit), and
   - **either** your documents (brand strategy PDF, Word file, presentation PDF/PPTX, notes .txt)
   - **or** a filled-in `project.md` (copy `projects/_TEMPLATE/project.md`).
3. At the bottom choose **"Create a new branch… and start a pull request"** → **Propose changes** → **Create pull request**.
4. Wait about 2 minutes. The engine:
   - writes the case study from your documents if there's no `project.md` (Claude reads the documents and looks at the images; it uses only facts in your material and marks anything to confirm with `<!-- CHECK: … -->`),
   - resizes the images, builds the page, adds the card to the Work page and updates the sitemap,
   - commits the result to the pull request.
5. Open the **Vercel preview link** in the pull request and check the page.
   - To change wording: open the pull request's **Files changed**, find `project.md`, click **⋯ → Edit file**, save to the same branch. It rebuilds by itself.
6. Happy with it? **Merge pull request**. It goes live on thewoleisaiah.vercel.app.

## Write a journal post

1. Copy `journal/_TEMPLATE/post.md` (or draft the post with Claude in chat and ask for "a post.md for my journal").
2. On github.com open **journal** → **Add file → Upload files**, drag in a folder named after the post (for example `before-the-logo`) containing `post.md` and any images.
3. Choose **Create a new branch and start a pull request**, check the Vercel preview, then **Merge**.

The engine builds `journal-<folder-name>.html`, lists it on the Journal page (newest first, by `date:`), shows topic filters once posts span more than one topic, and adds it to the sitemap. Set `draft: true` to keep a post off the site. Delete the folder to remove a post.

Topics (`category:`): `brand` (Brand Thinking), `digital` (Digital Design), `practice` (Creative Practice), `faith` (Faith & Purpose).

Inside a post: `## Heading`, `### Smaller heading`, paragraphs, `- bullets`, `1. numbered`, `> quote`, `![Alt](image "Caption")`, and the same `::: grid` block as projects.

## Add social or church media designs

Designs live in `gallery/<collection>/<YYYY-MM>/`, for example `gallery/church-media/2026-12/`.

1. On github.com open `gallery/church-media` (or `gallery/business`).
2. Open the month folder, or create it: **Add file → Upload files**, and type the folder name before the files, e.g. `2027-01/`.
3. Drag in the images (PNG or JPG; any size, the engine resizes them) and commit to a new branch.
4. Name files `church-NNN.jpg` (church media) or `social-NNN.jpg` (business, weddings), continuing the last number. Add a title in `captions.txt` (`2027-01/church-123.jpg: Watchnight Service`). End it with ` *` to feature it on the Work page.
5. Open the pull request, check the preview, merge.

New month folders appear at the top of the Social & church media page automatically. Delete an image to remove it.

## Add a client testimonial

Open `testimonials/testimonials.md` on github.com (pencil icon) and add a block:

```
- quote: "What the client said, in their words."
  name: Full Name
  role: Founder
  company: Company Name
  project: kraft-entertainment   # optional: links to that case study
  photo: full-name.jpg           # optional: upload the photo into the testimonials folder
```

The "What clients say" section appears on the homepage once there is at least one testimonial, and disappears if you remove them all. Only use real quotes, with the client's permission.

## Update an existing project

Edit `projects/<name>/project.md` on github.com (pencil icon). Choose "create a new branch" for a preview first, or commit straight to `main` to publish immediately. To swap an image, upload a new file **with the same name** into the project folder.

## Remove or hide a project

- Hide: set `draft: true` in its `project.md`.
- Remove: delete its folder. The engine deletes the page and the card.

## What controls what

| You change | Engine updates |
|---|---|
| `projects/<name>/project.md` | `case-<name>.html` or `logo-<name>.html` |
| `type`, `order` | position and number on the Work page |
| `featured: true` | the homepage grid (first 4 featured) |
| any project | Work page grids, "More projects" links, project count on the homepage, sitemap |

Pages the engine builds say so at the top. Don't edit those HTML files by hand, because the next build overwrites them. The page layout (navigation, footer) comes from `engine/page-template.html`. Edit that file to change every case study at once.

## The writing format

See `projects/_TEMPLATE/project.md`. Sections start with `## Heading` (`*stars*` make the italic part). Special blocks:

```
::: values      - **Title** — text            (2-column boxes)
::: points      - **Title** — text            (numbered explanation)
::: palette     - Name | #HEX | Role          (colour swatches)
::: type        - Typeface | Role | Why       (type specimen)
::: grid        two images side by side       (::: grid 3 for three)
![Alt text](image-name "Caption")             one image; add {brand} for a coloured frame
> Quote — Name, Role                          client quote
```

Every block ends with a line containing only `:::`. Image names are the file names without the extension.

## One-time setup

- **ANTHROPIC_API_KEY (optional, paid)**: only needed if you want case studies written automatically from raw documents. Without it, everything else still works: upload images plus a filled-in `project.md`. Folders without a `project.md` are skipped until one is added. To turn drafting on: **Settings → Secrets and variables → Actions → New repository secret**, name `ANTHROPIC_API_KEY`, value from console.anthropic.com.
- **Free way to get a project.md**: upload your brand documents and images in a Claude chat and ask for "a project.md for my portfolio engine". Paste the result into the project folder.
- **Workflow permission**: **Settings → Actions → General → Workflow permissions → Read and write permissions**.

## Run it on your computer (optional)

```
pip install -r engine/requirements.txt
python engine/draft.py            # needs ANTHROPIC_API_KEY
python engine/build.py
```
