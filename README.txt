NAWADURGA ELECTRONICS — RENDER UPGRADE

Files:
- main.py
- requirements.txt
- Procfile

IMPORTANT BEFORE DEPLOYING:
1. In Render > your Web Service > Environment, set:
   ADMIN_PASSWORD = choose a strong private password
   SECRET_KEY = a long random secret string
   SHOP_PHONE = 977XXXXXXXXXX (your verified WhatsApp number, digits only)
2. The current default WhatsApp number came from a public directory listing and must be verified.
3. In Render, add a Persistent Disk mounted at /opt/render/project/src/data.
   Then set SHOP_DB=/opt/render/project/src/data/nawadurga_shop.db
   and UPLOAD_FOLDER=/opt/render/project/src/static/uploads
   Note: Render persistent disks may require a paid plan. Without persistent storage,
   uploaded product photos and SQLite data can disappear on redeploy/restart.
4. Replace the existing main.py, requirements.txt and Procfile with these files.
5. Commit/push or upload the updated files to the same GitHub repository connected to Render.
6. Render should rebuild automatically. Open /login and sign in with ADMIN_PASSWORD.

EXISTING DATABASE:
The app keeps the old products table and imports its old image_url values into the new gallery.

PHOTO UPLOADS:
Select multiple photos in the admin dashboard. Use compressed JPG/WEBP images to stay under
the 12 MB total upload limit. Product photos are served from /static/uploads.
