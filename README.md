# CraftConnect – Local Artisan & Handicraft Marketplace

A beginner-friendly marketplace built with Python Flask, SQLite, HTML and CSS.

## Features
- User registration, login and logout
- Add, edit and delete your own products
- Product price in Indian rupees
- Product image upload
- Optional 3D model upload (`.glb`, `.gltf`, `.obj`, `.stl`)
- Search and category filtering
- Add and remove personal contacts
- Public contact form

## Project structure
```text
CraftConnect/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── craftconnect.db          # created automatically on first run
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── product_form.html
│   ├── product_detail.html
│   └── contact.html
└── static/
    ├── css/style.css
    └── uploads/             # uploaded images and 3D files
```

## Run on Windows
1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Create and activate a virtual environment (recommended):
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
4. Install packages:
   ```bash
   pip install -r requirements.txt
   ```
5. Start the app:
   ```bash
   python app.py
   ```
6. Open http://127.0.0.1:5000 in your browser.

The SQLite database is created automatically. The first account you register can begin adding products.

## Notes
- Change `SECRET_KEY` to a long random value before deployment. You can set it as an environment variable.
- This is a student/demo project. Before public deployment, add CSRF protection, email verification, stronger upload validation and production server configuration.
- 3D files are accepted and stored for download/reference; this starter project does not include an interactive 3D model viewer.
