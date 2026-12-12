# bbmarble_website

Source for https://www.bbmarble.com (GitHub Pages, deploys from `main`).

## Adding project photos

1. Put new photos in `assets/projects/<year>/`, named like `Kitchen-Cupertino-2026_01.jpg`
   (room first: Kitchen, Bathroom, Fireplace, Laundry, Outdoor or Other; then the city).
   Number photos 01, 02, ... within each room/city/year. Use "Bay Area" when the city is unknown.
   Photos with no known year go in `assets/projects/Archive/` without a year, e.g. `Fireplace-Bay Area_01.jpeg`.
   The Projects page lists them last, labelled "Before <earliest year>" (currently "Before 2018").
   A second job in the same city and year gets its own project: put its job number after the year,
   e.g. `Kitchen-San Jose-2026-2_01.jpeg` (a third job: `-2026-3_01`). The first job has no number.
2. Run `python3 generate_gallery.py`. It refreshes `gallery-data.json` and then rebuilds
   `projects.html` and the small preview images in `assets/projects-web/` (needs Pillow:
   `pip3 install Pillow`).
3. Optional: add a one-line description to the project in `project-notes.json`
   ("en", and "zh" for Chinese), then run `python3 build_projects.py` again.
4. Commit and push.

Don't edit `projects.html` by hand; it is rebuilt from the photos each time.

## Do not delete

`googlef7c619d9d0870451.html` verifies Google Search Console ownership.
