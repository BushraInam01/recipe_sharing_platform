
# Recipe Sharing Platform

A Django-based web application where users can create, discover, save, fork, and plan recipes. The platform also provides ingredient-based recipe search, nutrition information, and weekly shopping-list exports.

## Requirements

- Python 3.12 or newer
- PostgreSQL
- Git
- USDA FoodData Central API key (for live nutrition lookups)

## Features

### 1. User Authentication
- Custom user model with case-insensitive email-based login.
- User registration, login, and logout.
- Password validation and secure password hashing.
- User-specific recipe and meal-plan access.

### 2. Recipe Management
- Create recipes with ingredients and ordered cooking instructions.
- Edit and delete your own recipes.
- Specify preparation time, cooking time, servings, and visibility.
- Support public and private recipes.
- View and manage your own recipes.
- Explore publicly available recipes through the Explore Recipes page.
- Paginated recipe listings.

### 3. Ingredient-Based Search
- Search recipes using one or multiple ingredients.
- Support matching any or all entered ingredients.
- PostgreSQL Full-Text Search across recipe titles, descriptions, and ingredients.
- Respect public and private recipe permissions.
- Paginated search results.

### 4. Nutrition Calculator
- Look up ingredient nutrition information using USDA FoodData Central.
- Display calories, protein, carbohydrates, and fat per 100 grams.
- Cache retrieved nutrition information in the database.
- Protect existing complete shared nutrition records from unauthorized overwrites.
- Apply request rate limiting to USDA lookups.
- Handle unavailable API results and connection errors gracefully.

### 5. Save and Fork Recipes
- Save and remove recipes from your saved collection.
- Fork an existing recipe to create an independent copy.
- Preserve the original recipe and its ingredients and instructions.
- Track the source recipe of a fork.

### 6. Print-Friendly Recipe View
- Dedicated print-friendly recipe layout.
- CSS print media queries hide navigation and interactive controls when printing.

### 7. Weekly Meal Planner
- Create weekly meal plans.
- Schedule recipes for breakfast, lunch, and dinner.
- Search for recipes when adding meals.
- Manage planned meals and servings.
- Generate a consolidated shopping list.
- Export shopping lists as TXT and PDF files.

## Technology Stack

- **Backend:** Python, Django
- **Frontend:** Django Templates, HTML, CSS, JavaScript
- **Database:** PostgreSQL
- **Search:** PostgreSQL Full-Text Search
- **Nutrition Data:** USDA FoodData Central API
- **PDF Generation:** ReportLab
- **Environment Configuration:** python-dotenv
- **Caching:** Django local-memory cache by default

## Project Structure

```text
recipe_sharing_platform/
│
├── accounts/       # Authentication and custom user model
├── config/         # Django project settings and URLs
├── core/           # Homepage and shared functionality
├── nutrition/      # Nutrition calculator and USDA integration
├── planner/        # Weekly meal planning and shopping exports
├── recipes/        # Recipe management, saving, and forking
├── search/         # Ingredient and full-text search
│
├── templates/      # Django HTML templates
├── manage.py
├── requirements.txt
├── .env.example
└── .gitignore
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/BushraInam01/recipe_sharing_platform.git
cd recipe_sharing_platform
```

### 2. Create and Activate a Virtual Environment

**Linux / macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (Command Prompt):**

```bash
python -m venv venv
venv\Scripts\activate
```

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure PostgreSQL

Make sure PostgreSQL is installed and running.

Create a PostgreSQL database and user, and grant the user ownership of the database.

Example:

```sql
CREATE USER recipe_user WITH PASSWORD 'your_database_password';
CREATE DATABASE recipe_sharing_db OWNER recipe_user;
```

For running Django tests, the database user also needs permission to create test databases:

```sql
ALTER USER recipe_user CREATEDB;
```

### 5. Configure Environment Variables

Create a `.env` file in the project root using `.env.example` as a template.

Configure the following values:

```env
SECRET_KEY=your-django-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
SECURE_SSL_REDIRECT=False

DB_NAME=recipe_sharing_db
DB_USER=recipe_user
DB_PASSWORD=your_database_password
DB_HOST=localhost
DB_PORT=5432

USDA_API_KEY=your-usda-api-key
```

Obtain a USDA FoodData Central API key from:

https://fdc.nal.usda.gov/api-guide.html

Keep your actual `.env` file private. Never commit API keys, database passwords, or Django secret keys to GitHub.

### 6. Apply Database Migrations

```bash
python manage.py migrate
```

### 7. Create a Superuser (Optional)

```bash
python manage.py createsuperuser
```

### 8. Start the Development Server

```bash
python manage.py runserver
```

Open the application:

http://127.0.0.1:8000/

## Running Tests

Run the complete test suite:

```bash
python manage.py test
```

The project tests should run against PostgreSQL, using Django's PostgreSQL test database.

Additional checks:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
```

## Production Configuration

Before deploying the application:

1. Set `DEBUG=False`.
2. Configure `ALLOWED_HOSTS` with your actual domain.
3. Use a strong, private Django `SECRET_KEY`.
4. Configure PostgreSQL production database credentials.
5. Configure HTTPS at your hosting server or reverse proxy.
6. Set `SECURE_SSL_REDIRECT=True` only after HTTPS is working.
7. Configure production static-file serving.

When HTTPS is enabled, Django also enables secure session and CSRF cookies and configures HSTS.

If TLS terminates at a reverse proxy, configure the proxy to set the `X-Forwarded-Proto` header correctly. Only trust this header when it is controlled by your trusted proxy.

### Static Files

The project uses the following static-file configuration:

- `STATIC_URL = "static/"`
- `STATIC_ROOT = BASE_DIR / "staticfiles"`

Collect static files before deployment:

```bash
python manage.py collectstatic --noinput
```

Configure your production web server or hosting platform to serve the collected files.

### USDA Rate Limiting and Cache

USDA lookup requests are rate-limited using Django's cache.

The default local-memory cache is suitable for local development and single-process deployments. For multi-worker production deployments, configure a shared cache such as Redis so rate limits are shared across workers.

## Security

The application includes:

- Django password hashing and password validation.
- Case-insensitive email uniqueness and authentication.
- Login-required access to protected functionality.
- Ownership checks for private recipes and meal plans.
- Visibility checks for recipes, ingredients, and shopping lists.
- Permission checks for recipe saving and forking.
- Protection against unauthorized changes to complete shared nutrition records.
- CSRF protection for POST requests.
- ORM-based database queries.
- Environment-based secret and API-key configuration.
- Input validation and database constraints.
- Rate limiting for external USDA API requests.
- Secure cookie and HTTPS settings for production deployments.
