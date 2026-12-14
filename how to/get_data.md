# 📝 How to Get Request Form Data in Mozilla Firefox, Google Chrome, and Opera

Some scrapers send their request body as **form data** (`application/x-www-form-urlencoded`) instead of a JSON payload. These values are stored in `data/<platform>_data.json` and are sent when the platform config has `insert_data: True`.

This guide shows how to find and copy form data from a request using the browser's developer tools.

| Request body shown as | Content type | Save it in |
|-----------------------|--------------|------------|
| **Form Data** | `application/x-www-form-urlencoded` | `data/<platform>_data.json` (`insert_data: True`) |
| **Request Payload** (JSON) | `application/json` | `payload/<platform>_payload.json` (`insert_payload: True`), see [get_payload.md](get_payload.md) |



## 🌐 Google Chrome

1. **Open the Website**  
   Log in if the data needs an account, then open the page that loads the data you want.

2. **Open Developer Tools**  
   Press `F12` or `Ctrl + Shift + I` (Windows/Linux) or `Cmd + Option + I` (Mac).

3. **Go to the Network Tab**  
   Filter by **Fetch/XHR**, or type part of the API URL in the filter box (e.g. `graphql`, `api`).

4. **Trigger the Request**  
   Do the action that loads the data: reload, scroll, click "load more", open a tab. Many requests are only sent after an action, not on the first page load.

5. **Select the Request**  
   Click a request with method **POST** that points to the URL in your platform config.

6. **View the Form Data**  
   Open the **Payload** tab → **Form Data**.  
   - Use **view parsed** to see decoded values.  
   - Right-click a value → **Copy value** to copy it exactly.

7. **Check It Is the Right Request**  
   Open the **Response** tab and confirm it contains the data you want. Sites often send many requests to the same URL with different form data.



## 🦊 Mozilla Firefox

1. Open the website (log in if needed) and press `F12` or `Ctrl + Shift + I`.
2. Go to the **Network** tab and filter by **XHR** or by part of the API URL.
3. Do the action that loads the data (reload, scroll, click).
4. Click the **POST** request.
5. Open the **Request** tab → **Form data** and copy the values you need.
6. Check the **Response** tab to confirm it is the right request.



## 🧭 Opera Browser

> Opera uses the **same DevTools** as Google Chrome since it's Chromium-based.

1. Open the website and press `Ctrl + Shift + I`.
2. Go to the **Network** tab, filter by **Fetch/XHR**.
3. Trigger the request, then click it.
4. Open **Payload** → **Form Data** and copy the values.



## 📄 Fill the Data File

Copy each form field into `data/<platform>_data.json` as a key/value pair. Replace every placeholder (`INSERT ...` or `FIND THIS ITEM IN DATA`).

```json
{
    "field_one": "value",
    "field_two": "value"
}
```

### Fields That Contain JSON

Some form fields hold a JSON object as text (for example GraphQL `variables`). In the data file it must stay a **string**, so every `"` inside it is escaped as `\"`:

```json
{
    "variables": "{\"count\":3,\"cursor\":null,\"id\":\"12345\"}"
}
```

> 💡 **Easier way:** paste the copied value as-is into a file named `value.txt` in the project folder, then run this from the project folder (change the file name and field name to yours). It escapes the value and writes it into the data file. Delete `value.txt` afterwards.
>
> ```powershell
> py -c "import json, sys; p, key, src = sys.argv[1:4]; d = json.load(open(p, encoding='utf-8-sig')); d[key] = json.dumps(json.load(open(src, encoding='utf-8-sig')), separators=(',', ':')); json.dump(d, open(p, 'w', encoding='utf-8'), indent=4, ensure_ascii=False); print(key, 'updated in', p)" data/facebook_data.json variables value.txt
> ```



## ✅ Tips

- Copy all fields from the **same** request. Tokens, query ids and variables usually belong together.
- Tokens in form data (e.g. CSRF tokens such as Facebook's `fb_dtsg`) are tied to your login session. If the site also needs cookies, set `insert_cookies: True` and fill the cookie file too, see [get_cookie.md](get_cookie.md).
- Values expire when your session changes (log out, password change). Copy them again if a scraper that used to work starts failing.
- A field like `cursor` or `offset` marks where in a list the request starts. Copying it from a scrolled page means every run returns the same slice.
- ⚠️ **Form data with tokens is secret.** Don't commit filled data files or push them to GitHub, and avoid `git add .` while they contain real values.



## 🛠️ Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| `Data is not configured correctly` | The data file still has `FIND THIS ITEM IN DATA` | Fill in the real values |
| `500` / `400` error | A field is missing, still a placeholder, or invalid JSON | Copy all fields again from the same request |
| `401` / `403`, or an error like "rate limit" | Token expired, or cookies missing | Copy fresh values and cookies |
| Response has no useful data | Wrong request copied | Check the **Response** tab and pick another request |



## ✅ Summary Table

| Browser | DevTools Shortcut | Network Tab | Form Data Location         |
|---------|-------------------|-------------|----------------------------|
| Chrome  | Ctrl+Shift+I      | Yes         | Network → Payload → Form Data |
| Firefox | Ctrl+Shift+I      | Yes         | Network → Request → Form data |
| Opera   | Ctrl+Shift+I      | Yes         | Network → Payload → Form Data |
