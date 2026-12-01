NAWADURGA ELECTRONICS — FINAL WEBSITE PACKAGE
Python Flask | Render deployment | Gold + pearl-white storefront

FILES
- main.py: complete Flask website
- requirements.txt: dependencies
- Procfile: Render start command

50 CUSTOMER + ADMIN FEATURES IN THIS BUILD
01. Premium gold and pearl-white visual theme
02. Responsive desktop layout
03. Responsive mobile layout
04. Sticky mobile-friendly navigation
05. Larger mobile form controls
06. Accessible skip-to-content link
07. Adjustable text size (A-/A+)
08. High-contrast toggle
09. Reduced-motion preference support
10. Keyboard shortcut / to focus search
11. Search-engine page title and description
12. Open Graph page metadata
13. Homepage promotional hero
14. Shop location section and Google Maps search link
15. WhatsApp shop contact shortcut
16. Product-specific prefilled WhatsApp enquiry
17. Customer enquiry form
18. Enquiry records saved in SQLite
19. Product categories
20. Category filtering
21. Smart keyword search across name, brand, category and description
22. Company / brand filtering
23. Minimum price filter
24. Maximum price filter
25. Newest-first sorting
26. Lowest-price-first sorting
27. Highest-price-first sorting
28. Popular-products sorting
29. New-arrivals section
30. Best-sellers section
31. Discount percentage badges
32. Original-price display
33. Product cards with category and brand
34. Multiple photo upload per product
35. Product photo thumbnails
36. Full-size product photo zoom
37. Product comparison selection
38. Compare up to four products
39. Side-by-side comparison table
40. Admin password login
41. Admin add-product form
42. Admin edit-product form
43. Admin delete-product action
44. Admin multiple-photo management
45. Admin brand/company field
46. Admin selling-price field
47. Admin original-price field for discount display
48. Admin new-arrival and best-seller toggles
49. Product view counter
50. Product catalogue CSV export

ALSO INCLUDED
- FAQ page at /faq
- Privacy information page at /privacy
- Existing products table is retained; new columns are added safely when missing.
- Existing image_url values are imported into the photo gallery.
- No mobile phones or mobile accessories are included in the default categories.

RENDER SETUP
1. Replace main.py, requirements.txt and Procfile in the SAME GitHub repository connected to your Render service.
2. In Render > your Web Service > Environment, set:
   ADMIN_PASSWORD = your own strong private password
   SECRET_KEY = a long random secret value
   SHOP_PHONE = your WhatsApp number in international digits only, e.g. 97798XXXXXXXX
3. Verify SHOP_PHONE before customers use WhatsApp links. The default value in the code is only a placeholder and may not be your correct WhatsApp number.
4. Set SHOP_DB and UPLOAD_FOLDER to persistent-disk paths if you have persistent storage.
5. Save environment variables, then Deploys > Manual Deploy > Deploy latest commit.
6. Open https://YOUR-RENDER-SERVICE.onrender.com/login to access the admin dashboard.

FREE-HOSTING LIMITATIONS — PLEASE READ
- The code and app dependencies use free/open-source software and do not require paid APIs.
- Render's free web service can sleep when idle and may take time to wake.
- Render free instances do not provide durable persistent disk storage. SQLite data and uploaded images stored on the temporary filesystem can be lost on restart, redeploy, or instance replacement. A persistent disk is generally a paid Render feature. Therefore, a fully reliable always-persistent shop with product uploads cannot be guaranteed on Render's free tier.
- The default Render onrender.com subdomain is free. A custom domain usually costs money unless you already own one.
- Keep local backups of your database and uploaded images.

SECURITY
- Never share ADMIN_PASSWORD or SECRET_KEY publicly.
- Use a strong unique password and set SECRET_KEY in Render Environment.
- This is a small-shop starter application. Before handling sensitive customer data or high traffic, add CSRF protection, rate limiting, secure backup automation and a production database/storage service.
