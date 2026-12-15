# Free hosting: Render + TiDB Cloud

Puts the whole app online at `https://<name>.onrender.com`, with HTTPS, at no cost. Good for demos, testing and a small pilot. Render advises against running production apps on its free plan.

| Part | Where it runs |
| --- | --- |
| Web app, API and background jobs | One free Render web service ([render.yaml](../render.yaml), [deploy/free](../deploy/free)) |
| Database and uploaded files | One free TiDB Cloud Starter instance (MySQL-compatible, 5 GiB) |

## 1. Create the database

1. Sign up at https://tidbcloud.com.
2. On the **My TiDB** page click **Create Resource** and choose **Starter**, on AWS in **Singapore** (the same region as the app).
3. Open the instance, click **Connect**, then **Generate Password**. Keep the **host**, **username** (it looks like `3pTAoNNegb47Uc8.root`) and **password**. The password is shown only once.

You don't need to create a database or tables; the app does it when it first starts.

## 2. Deploy the app

1. Open https://render.com/deploy?repo=https://github.com/sumankoley-droid/test and sign up or log in.
2. Fill in what it asks for:

   | Field | Value |
   | --- | --- |
   | `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD` | From step 1 |
   | `ADMIN_EMAIL` | The email you will log in with as admin |
   | `ADMIN_PASSWORD` | 12 or more characters |

3. Start the deploy. When the service shows **Live**, open its `onrender.com` address and log in as the admin.
4. In the service's **Environment** page, copy `DATA_ENCRYPTION_KEY` somewhere safe. Saved bank details cannot be read without it. You can now delete `ADMIN_PASSWORD` there; it is only used while no admin exists.

To update the site later, push to GitHub, then choose **Manual Deploy** in Render. For automatic deploys, connect your GitHub account to the service.

## Limits of the free plan

- **It sleeps** after 15 minutes without visitors. The next visitor waits about a minute or more.
- **Background jobs stop while it sleeps**, so class reminders, fee dues and emails go out late, or when someone next opens the site.
- **Email needs port 2525.** Render's free plan blocks SMTP ports 25, 465 and 587. Choose an email provider that offers 2525 and set `SMTP_PORT=2525`.
- **Online payment is off** (`PAYMENT_GATEWAY=none`) until you add Razorpay keys.
- **No automatic backups are set up.** Export the database from time to time.
- Demo data cannot be added: `seed_demo` refuses to run in production.

## If something goes wrong

Open **Logs** in Render.

| Log message | Fix |
| --- | --- |
| `Access denied` or `Missing user name prefix` | Copy the full username again, including the part before `.root`, or generate a new password |
| `Can't connect to MySQL server` | Check `MYSQL_HOST`, and that the TiDB instance's networking page allows public connections |
| `Admin not created: ...` | Correct `ADMIN_EMAIL` or `ADMIN_PASSWORD` in **Environment**; saving restarts the app |

## Moving to a paid server

Use `docker-compose.yml` on any server with Docker. Keep the same `DATA_ENCRYPTION_KEY`, and keep `UPLOAD_STORE=database` so that existing uploads still open.
