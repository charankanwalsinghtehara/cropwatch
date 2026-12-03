# CropWatch -- Community Pest & Disease Intelligence Network

> **One Farmer's Report. A Whole Community's Early Warning.**

CropWatch is a Django-based agricultural intelligence platform concept
and hackathon prototype specification. It is designed to help farmers
document crop problems, map field boundaries, share geolocated
observations, and surface potential pest or disease activity for nearby
communities and agricultural officers.

**Important:** This README describes the intended product and
implementation requirements. It does not assert that every feature is
already implemented. Verify the repository and run the checks listed
below before describing any capability as complete.

------------------------------------------------------------------------

## Table of contents

-   [Project goals](#project-goals)
-   [Core capabilities](#core-capabilities)
-   [Technology principles](#technology-principles)
-   [Data and trust principles](#data-and-trust-principles)
-   [Suggested workflows](#suggested-workflows)
-   [Outbreak detection](#outbreak-detection)
-   [Demo scenario](#demo-scenario)
-   [Security and privacy](#security-and-privacy)
-   [Development setup](#development-setup)
-   [Validation and testing](#validation-and-testing)
-   [Implementation priorities](#implementation-priorities)
-   [Project status](#project-status)

## Project goals

CropWatch aims to:

1.  Make it easy for farmers to submit crop observations, including
    photos, optional voice notes, and voice-assisted text.
2.  Let farmers map and save the boundaries of their fields.
3.  Display reports and field boundaries on an interactive geospatial
    map.
4.  Identify groups of similar, nearby reports using transparent,
    configurable rules.
5.  Provide in-app awareness notifications to relevant users.
6.  Give agricultural officers a workflow to review reports and verify
    or resolve potential clusters.

CropWatch is an early-warning and information-sharing tool. It is not a
substitute for laboratory diagnosis, field inspection, or advice from
qualified agricultural extension professionals.

## Core capabilities

The following are target capabilities. Their actual availability depends
on implementation in the repository.

### Farmer reporting

A report may contain:

-   Farmer identity or anonymous-reporting choice, subject to the
    application's access rules
-   Crop type and suspected pest or disease
-   Symptoms, severity, and free-text observations
-   GPS coordinates or a manually selected map location
-   An optional associated field
-   Multiple supporting photographs
-   An optional recorded voice note
-   A reviewed speech-to-text transcription
-   Submission time and verification status

The application should validate inputs, preserve recoverable form data
after errors, prevent accidental duplicate submissions, and show success
only after Django confirms persistence.

### Voice-assisted reporting

Use browser-native capabilities where available:

-   Web Speech API for speech recognition
-   MediaRecorder for optional voice-note recording
-   SpeechSynthesis for optional spoken instructions and alerts

Prioritize English, Hindi, and Punjabi language choices, while
reflecting the actual language support of the browser and device. Speech
recognition is not universally supported and may require network access.
Always allow manual editing and entry. Never submit an unreviewed
transcription automatically.

### Crop photo evidence

Farmers should be able to take a photo on supported mobile devices or
select an existing image. Provide previews, replacement and removal
controls, file-size and format validation, and a configurable per-report
image limit (five is the suggested demo limit).

Supported target formats: JPEG, PNG, and WebP. Validate both declared
MIME type and actual file content on the server. Store files through
Django's configured media storage rather than as database binary fields.

Photos are evidence for farmers and reviewers. Do not claim automated
disease recognition unless a genuine, validated recognition system is
integrated and evaluated.

### Field boundary mapping

Farmers should be able to draw, edit, name, and save field polygons on a
Leaflet map. Optional field metadata may include:

-   Crop type
-   Sowing date
-   Irrigation information
-   Notes
-   Approximate area in acres and hectares

Calculate area from polygon geometry where practical and label it
approximate. Store validated GeoJSON or use the existing PostGIS
configuration when available. Reports can be associated with a saved
field and displayed within its boundary.

### Outbreak intelligence map

The map is intended to display:

-   Farmer report markers and severity
-   Field boundary polygons
-   Potential report clusters and awareness zones
-   Filter controls for crop, suspected issue, severity, and report age
-   Layer visibility controls
-   Interactive report and cluster details
-   A replayable synthetic demonstration timeline

Suggested activity colors:

  Color    Meaning
  -------- ----------------------------
  Green    Low reported activity
  Amber    Moderate reported activity
  Orange   Elevated reported activity
  Red      High reported activity

These colors represent reported activity, not validated infection
probability. A field inside an awareness zone must not be described as
infected solely because of its location.

### Officer review

An officer-facing workflow should support:

-   Reports awaiting review
-   Potential clusters and their supporting reports
-   Evidence and field context
-   Inspection prioritization
-   Verification and resolution status changes
-   Historical incident review

Keep reported, suspected, expert-verified, and resolved states distinct.

### Notifications

The prototype may provide in-app notification history, read/unread
state, and cluster-linked alerts. Any simulated notification must be
visibly labelled as simulated. Do not claim that an SMS, email, push
notification, or community alert was delivered unless a real delivery
integration confirms it.

### Agricultural guidance

Guidance records should include crop, suspected issue, symptoms,
prevention and monitoring information, source, and verification status.
Do not invent official treatment recommendations or pesticide dosages.
If verified local guidance is unavailable, direct farmers to their local
agricultural extension officer.

### Offline-friendly experience

Where practical, allow report drafts and form metadata to be retained
locally and retried after connectivity returns. Clearly distinguish
drafts, pending submissions, and successfully persisted reports. Do not
imply that maps, speech recognition, or synchronization work fully
offline unless tested.

## Technology principles

Preserve the existing repository architecture and configuration. Inspect
the project before changing it.

Preferred technologies when compatible with the current codebase:

  -----------------------------------------------------------------------
  Area                                Preferred approach
  ----------------------------------- -----------------------------------
  Backend                             Existing Django project and Django
                                      ORM

  API                                 Existing routes; Django REST
                                      Framework only if appropriate

  Database                            Existing database;
                                      PostgreSQL/PostGIS where practical

  Maps                                Leaflet and compatible
                                      React-Leaflet integration if React
                                      is already used

  Field drawing                       Compatible Leaflet drawing plugin,
                                      such as Leaflet-Geoman or
                                      Leaflet.draw

  Geospatial calculations             PostGIS or an appropriate
                                      geometry/geodesic library

  Charts                              Existing charting library or
                                      Recharts if already suitable

  Icons                               Existing icon system or Lucide

  Voice                               Browser Web Speech API,
                                      MediaRecorder, SpeechSynthesis

  Camera                              HTML file input and browser camera
                                      capture

  Storage                             Existing Django media/storage
                                      configuration
  -----------------------------------------------------------------------

### No-paid-API requirement

The prototype should not depend on paid API usage. Do not add Google
Maps billing APIs, paid Mapbox services, paid geocoding, paid AI
recognition, paid speech services, paid SMS, or mandatory paid cloud
storage.

OpenStreetMap-compatible tiles may be used only in accordance with the
selected tile provider's usage policy. Public tile servers should not be
treated as unlimited production infrastructure.

## Data and trust principles

-   A farmer-submitted issue is a **suspected** problem until
    appropriately verified.
-   A geographical cluster is a signal for review, not proof of disease.
-   Synthetic demonstration records must be visibly labelled `DEMO` and
    kept distinguishable from real reports.
-   Do not fabricate model outputs, scientific evidence, delivery
    receipts, or test results.
-   Record timestamps and coordinates consistently.
-   Make verification status and source provenance visible.
-   Keep user-uploaded media access controlled according to the
    application's authentication and privacy model.

## Suggested workflows

### Farmer workflow

1.  Open the report form.
2.  Enter crop and suspected issue details manually or use speech
    recognition.
3.  Review and edit any speech transcription.
4.  Capture or upload supporting photos.
5.  Optionally record and attach a voice note.
6.  Select the current location or choose a saved field.
7.  Review the report and submit.
8.  See a success state only after the server confirms the report was
    saved.

### Field workflow

1.  Open the field map.
2.  Draw a polygon around the field.
3.  Edit vertices and correct the boundary.
4.  Enter a field name and optional crop details.
5.  Review the approximate calculated area.
6.  Save the field and associate future reports with it.

### Officer workflow

1.  Review reports awaiting verification.
2.  Inspect their evidence, location, and associated field.
3.  Review any potential cluster and its underlying reports.
4.  Record an inspection or verification decision.
5.  Update the cluster status with an auditable action.

## Outbreak detection

A configurable demonstration rule may flag a potential cluster when it
contains:

-   At least **3** similar reports
-   Within **2 km**
-   Within **72 hours**
-   With matching crop type
-   With matching suspected pest or disease

Use actual report coordinates and timestamps. Use PostGIS spatial
queries where configured, otherwise use an appropriate geographical
distance calculation. Avoid duplicate active alerts for the same
cluster.

Suggested lifecycle:

1.  Individual observation
2.  Potential cluster
3.  Alert issued
4.  Expert verified
5.  Resolved

These thresholds are prototype parameters only. They are not
scientifically validated outbreak criteria and must be configurable
rather than presented as universal agricultural thresholds.

## Demo scenario

The proposed judge demonstration is a synthetic Wheat Yellow Rust
scenario:

1.  Create multiple nearby synthetic reports with consistent coordinates
    and varied timestamps.
2.  Add synthetic field polygons.
3.  Display synthetic photo placeholders with an unmistakable `DEMO`
    label.
4.  Run the configured clustering rule.
5.  Show the resulting potential cluster and a simulated in-app alert.
6.  Let an officer review and change the verification status.
7.  Replay the timeline so the visible map data changes across the
    scenario.

Keep synthetic data separate from real farmer reports, or enforce clear
labels and filters everywhere it appears.

## Security and privacy

At minimum:

-   Validate all report fields and coordinates server-side.
-   Validate GeoJSON structure, coordinate ranges, closed polygon rings,
    and minimum vertex counts.
-   Check polygon validity and self-intersection where supported.
-   Validate uploaded file size, extension, MIME type, and actual
    content.
-   Generate safe, unique upload filenames; do not trust user-supplied
    paths.
-   Apply authentication and authorization to reports, fields, and
    private media.
-   Protect state-changing requests with the project's CSRF protections.
-   Avoid exposing private media through guessable public URLs.
-   Keep secrets out of source control and client-side bundles.
-   Apply appropriate upload limits and error handling.
-   Preserve existing migrations and database configuration.

## Development setup

Because the repository's exact layout, dependency manager, environment
variables, and database settings must be preserved, use the existing
project instructions as the source of truth. Do not replace the database
or create a new backend framework to follow this generic outline.

### 1. Inspect the repository

From the project root:

``` bash
pwd
find . -maxdepth 2 -type f | sort | head -200
```

Inspect the existing README, Django settings, URL configuration, models,
migrations, frontend package manifest, and environment example files
before making changes.

### 2. Configure the existing environment

Activate the project's existing virtual environment and install
dependencies using its current dependency file, for example:

``` bash
# Use the command appropriate to the repository:
pip install -r requirements.txt
```

If the frontend has a package manifest, use the package manager and
lockfile already present:

``` bash
npm install
```

Do not run both commands blindly if the project uses a different
environment or package manager. Do not install a dependency until
compatibility and necessity have been checked.

### 3. Configure environment variables

Use the project's existing `.env` or environment-variable convention.
Keep secrets local and never commit them. Consult the Django settings
and existing environment example for required variable names; do not
assume names or values.

### 4. Inspect migrations and database state

Before applying migrations:

``` bash
python manage.py showmigrations
python manage.py makemigrations --check --dry-run
```

Only apply migrations after reviewing the proposed changes and
confirming the configured database is the intended development database:

``` bash
python manage.py migrate
```

Never delete migrations, reset the database, or run destructive database
commands as a setup shortcut.

### 5. Run the application

Use the repository's existing frontend and backend run commands. For a
conventional Django development server, the backend command is:

``` bash
python manage.py runserver
```

If a separate frontend exists, follow its existing scripts in
`package.json` rather than assuming a particular command.

## Validation and testing

Run checks that match the code actually present:

``` bash
python manage.py check
python manage.py test
python manage.py showmigrations
python manage.py makemigrations --check --dry-run
```

For a frontend with a package manifest, inspect available scripts and
run its production build and tests. For example:

``` bash
npm run
npm run build
```

### End-to-end acceptance checklist

-   [ ] Submit a valid farmer report and verify it persists in Django.
-   [ ] Confirm invalid fields show useful errors and entered data is
    recoverable.
-   [ ] Capture or upload a supported photo and verify the saved
    attachment.
-   [ ] Reject oversized or invalid uploads.
-   [ ] Use speech recognition where supported; edit the transcript
    before submission.
-   [ ] Record, play, delete, and attach a voice note where supported.
-   [ ] Draw, edit, validate, and save a field polygon.
-   [ ] Verify the field geometry and approximate area.
-   [ ] Associate a report with a saved field.
-   [ ] Display reports and field polygons on the map.
-   [ ] Filter map data and toggle layers.
-   [ ] Generate a potential cluster from actual coordinates and
    timestamps.
-   [ ] Confirm duplicate active alerts are not created.
-   [ ] Create an in-app notification and verify its simulated/real
    status is accurate.
-   [ ] Review a report as an officer and update its verification
    status.
-   [ ] Replay the synthetic scenario and confirm the map data changes.
-   [ ] Test responsive layouts, browser permissions, offline drafts,
    and retry behavior.

Document only checks that were actually executed and their real
outcomes.

## Implementation priorities

Recommended order:

1.  Inspect the existing Django and frontend architecture.
2.  Improve the existing interface without replacing its framework.
3.  Implement the interactive outbreak map.
4.  Add field boundary drawing and persistence.
5.  Complete farmer reporting and Django persistence.
6.  Add camera photo capture and secure uploads.
7.  Add browser-based speech recognition with manual fallback.
8.  Add optional voice-note recording and playback.
9.  Implement geographical and temporal clustering.
10. Add in-app notifications with honest delivery status.
11. Add sourced agricultural guidance.
12. Add officer verification.
13. Add synthetic outbreak replay.
14. Run backend, frontend, security, and end-to-end checks.

Prefer small, targeted patches. Reuse existing models, routes,
components, utilities, and migrations wherever possible. Do not rewrite
entire files when a focused change is sufficient.

## Project status

This README is a product and implementation brief, not a completion
certificate. Update this section after inspecting and testing the actual
repository.

  Area                                     Status
  ---------------------------------------- ------------------
  Existing Django architecture inspected   Not yet verified
  Farmer reporting and persistence         Not yet verified
  Photo upload and validation              Not yet verified
  Voice recognition and voice notes        Not yet verified
  Field polygon drawing and persistence    Not yet verified
  Outbreak map and filters                 Not yet verified
  Geospatial cluster detection             Not yet verified
  In-app notifications                     Not yet verified
  Officer verification workflow            Not yet verified
  Synthetic demo and replay                Not yet verified
  Automated and end-to-end tests           Not yet verified

------------------------------------------------------------------------

**CropWatch --- One Farmer's Report. A Whole Community's Early
Warning.**
