# Recipe Sharing Platform

A Django-based web application where users can create, discover, save, fork, and plan recipes. The platform also provides ingredient-based recipe search, nutrition information, and weekly shopping-list exports.

## Requirements

- Python 3.12 or newer
- PostgreSQL
- Git
- USDA FoodData Central API key (for live nutrition lookups)

## Features

### 1. User Authentication
- Custom user model with email-based login.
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

### 3. Ingredient-Based Search
- Search recipes using one or multiple ingredients.
- Support matching any or all entered ingredients.
- PostgreSQL Full-Text Search across recipe titles, descriptions, and ingredients.
- Respect public and private recipe permissions.

### 4. Nutrition Calculator
- Look up ingredient nutrition information using USDA FoodData Central.
- Display calories, protein, carbohydrates, and fat per 100 grams.
- Cache retrieved nutrition information in the database.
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

## Security

The application includes:

- Django password hashing and password validation.
- Login-required access to protected functionality.
- Ownership checks for private recipes and meal plans.
- Permission checks for recipe saving and forking.
- CSRF protection for POST requests.
- ORM-based database queries.
- Environment-based secret and API-key configuration.
- Input validation and database constraints.