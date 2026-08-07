# CampusSuite

> A collaborative learning platform for schools, teachers, and students. Create rooms, share files, track attendance, and bring your classroom online.

CampusSuite is a Django-powered web application where anyone can create a room (secured by an ID and password) and organize shared files, videos, images, and discussions under per-room subjects. Schools and institutes can go further with a built-in student management and attendance system.

## Features

**Collaborative Rooms**
- Create rooms and invite others with a unique room ID + password
- Browse, search, and filter all rooms on the home screen
- Role-based access: admin, moderator, and member with fine-grained permissions

**Subject-Based File Sharing**
- Organize files, videos, images, and documents under subjects inside each room
- Upload up to 10 attachments per post with a title and rich description
- Automatic WebP conversion of JPG/PNG images and file-type auto-detection
- Pin important posts, hide files from regular members, and preview supported files inline
- Per-subject upload permissions (all / admin & mod / admin only)

**Comments & Discussions**
- Threaded comments with nested replies on every post
- Comment images, likes, and a set of emoji reactions (👍 ❤️ 😂 🔥 …)
- Pin up to 2 comments per post, edit, and soft-delete comments with moderator/admin moderation

**School & Community Management**
- Register a school and receive a unique school code
- Register students with admission numbers, roll numbers, class, and section
- Bulk-import students from CSV or Excel (downloadable templates included)
- Self-enrollment with approval workflow and shareable invite links for students and teachers
- In-app notifications for enrollments, approvals, and attendance

**Attendance & Timetable**
- Take attendance per subject or per room for any date
- Mark present / absent / leave with optional notes
- Weekly repeatable timetable model for scheduled classes

## Tech Stack

| Layer          | Technology                                                                 |
| -------------- | ---------------------------------------------------------------------------- |
| Backend        | Django 5.2, Gunicorn                                                          |
| Database       | PostgreSQL (production), SQLite (development)                                 |
| Frontend       | Django templates + custom HTML/CSS/JS                                         |
| Media Storage  | Cloudflare R2 (S3-compatible) via `django-storages` + `boto3`, local in dev  |
| Static files   | WhiteNoise                                                                    |
| Image handling | Pillow (WebP conversion)                                                       |
| Excel/CSV      | openpyxl                                                                      |
| Deployment     | Render (`render.yaml` + `Procfile`)                                           |

## Project Structure

```
StudentApp/          Project configuration (settings, URLs)
├── settings.py      Env-driven settings (DB, R2 storage, security)
├── urls.py          Root route includes
├── rooms/           Rooms, communities, and room memberships
├── subjects/        Subjects, file posts, attachments, comments, reactions
├── schools/         Schools, students, invite links, attendance, timetable
├── accounts/        User registration
├── templates/       All HTML templates
└── static/css/      Styling
```

## Getting Started

### Prerequisites

- Python 3.11+
- pip

### Local Setup

```bash
# 1. Clone the repository
git clone https://github.com/Arthur-101/CampusSuite.git
cd CampusSuite

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Optional) Configure environment variables
cp .env.example .env

# 5. Apply migrations and run the server
python manage.py migrate
python manage.py runserver
```

Visit http://127.0.0.1:8000/ — you'll land on the CampusSuite homepage. Register an account, create a room, and share the room ID + password with others.

### Defaults

- Local development uses SQLite (`db.sqlite3`) and local media storage — no configuration needed.
- If a `.env` file with `DATABASE_URL` / `R2_*` values is present, production settings are used automatically.

## Environment Variables

Copy `.env.example` to `.env` and fill in your values.

| Variable                | Required (prod) | Description                                  |
| ----------------------- | --------------- | -------------------------------------------- |
| `SECRET_KEY`            | Yes             | Django secret key — keep it secret           |
| `DEBUG`                 | Yes             | `"True"` in dev, `"False"` in production     |
| `ALLOWED_HOSTS`         | Yes             | Comma-separated hostnames                   |
| `DATABASE_URL`          | Yes             | PostgreSQL connection string (production)    |
| `R2_ACCESS_KEY_ID`      | If using R2    | Cloudflare R2 access key                     |
| `R2_SECRET_ACCESS_KEY`  | If using R2    | Cloudflare R2 secret key                     |
| `R2_BUCKET_NAME`        | If using R2    | Cloudflare R2 bucket name                    |
| `R2_ENDPOINT_URL`       | If using R2    | e.g. `https://<account-id>.r2.cloudflarestorage.com` |
| `R2_CUSTOM_DOMAIN`      | No              | Custom domain for serving R2 media           |

## Deployment

The included `render.yaml` deploys CampusSuite on [Render](https://render.com) with a free PostgreSQL database.

1. Push the repository to GitHub.
2. In Render, create a **Blueprint** from `render.yaml` (or a new Web Service pointing at the repo).
3. The build command runs `pip install`, `collectstatic`, and `migrate` automatically.
4. Set the remaining environment variables in the Render dashboard (`SECRET_KEY` is auto-generated).
5. Configure Cloudflare R2 and set the `R2_*` variables to store uploads in the cloud instead of the local filesystem.

## Usage Guide

1. **Register** an account.
2. **Create a room** — you become its admin. Share the generated room ID + password.
3. **Join a room** — enter the room ID and password from the home screen.
4. **Create subjects** (admins/mods) and upload files, or start text posts.
5. **Discuss** — comment, reply, react, and pin comments on any post.

**School mode (optional):**
1. Create a school and get its unique code.
2. Add students manually or bulk-import them from a CSV/Excel template.
3. Create rooms under the school and enroll students.
4. Start attendance sessions per subject or room and mark P/A/L records.

## Contributing

Contributions are welcome. Please open an issue or a pull request for any improvements.

## License

No license is currently specified. Reach out to the author for permission before reusing this code.