# Spec coverage: Tuition Management System.docx

Every feature in Sections 1–17 of the spec is built. Each row names the screen where you see it and the API behind it. Rows marked "Partly" describe what is missing.

Status as of 11 Dec 2026. The backend has 117 tests and the end-to-end run covers 45 checks across every role.

## Accounts, teachers and bookings (Sections 2–5)

| Spec item | Status | Where |
| --- | --- | --- |
| Register and log in as admin, teacher or student; role checked on the server for every page and action | Built | `/login`, `/register`, `/become-a-tutor`; `api/deps.py` |
| Teacher profile, documents, Pending status, admin approve / reject with reason / suspend / reinstate | Built | `/teacher/profile`, `/admin/teachers` |
| Suspension hides the profile, blocks login, cancels pending bookings | Built | `admin/service.py` |
| Search approved teachers by subject, city, mode, fee, rating | Built | `/tutors` |
| Booking request, accept / reject with note, cancel, complete; contact details shared only after acceptance | Built | `/tutors/[id]`, `/student/bookings`, `/teacher/bookings` |
| One review per completed booking, shown on the profile | Built | `/student/bookings`, `/tutors/[id]` |
| Block / unblock students; view and cancel all bookings | Built | `/admin/students`, `/admin/bookings` |
| Status flows and business rules of Section 5 | Built | enforced in each service; covered by tests |

## Online exams and tests (Section 6)

| Spec item | Status | Where |
| --- | --- | --- |
| Test settings: window, duration, total and pass marks, negative marking, shuffling, result display, correct answers, re-attempts | Built | `/teacher/tests/new`, `/teacher/tests/[id]` |
| All 7 question types; text, image, options, answer, marks, explanation | Built | `/teacher/question-bank` |
| Question bank by subject and chapter, reusable | Built | `/teacher/question-bank` |
| Bulk upload from Excel/CSV with template, preview and error checking | Built | `/teacher/question-bank/upload` |
| Question-paper PDF | Built | `/teacher/tests/[id]` |
| Assign to all students, chosen students or a batch; publish; notify | Built | `/teacher/tests/[id]`, `/teacher/batches` |
| Test status flow Draft → Scheduled → Live → Closed → Results Published; questions locked once Live | Built | `exam-clock` job |
| My Tests (Upcoming / Available / Completed), instructions, exam screen with server timer, palette, auto-save, submit, auto-submit, no re-entry | Built | `/student/tests`, `/student/tests/[id]/attempt` |
| Anti-cheating: per-student shuffle, tab-switch limit, copy and right-click disabled, window-only access | Built | exam screen + server checks |
| Correct answers never sent to the browser before submission | Built | tested in `test_exams_taking.py` |
| Auto-grading with negative marks; manual grading from Pending Evaluation | Built | `/teacher/evaluations` |
| Result: score, %, pass/fail, counts, time taken, rank, question review, PDF result card | Built | `/student/tests/[id]/result` |
| Teacher analysis: student scores, average / high / low, pass %, question difficulty, Excel export | Built | `/teacher/tests/[id]/results` |
| Progress page: score chart over time, subject-wise performance | Built | `/student/progress` |
| Admin: all tests and results, remove an inappropriate test | Built | `/admin/tests` |

## Online classes (Section 14)

| Spec item | Status | Where |
| --- | --- | --- |
| Schedule with title, topic, subject, time, duration, platform, link, ID, passcode, invitees or batch, notes | Built | `/teacher/classes/new` |
| Recurring classes, one shared link or one per class | Built | `/teacher/classes/new` |
| Option 1: paste a link; only meet.google.com and zoom.us accepted | Built | `classes/service.py` |
| Option 2: automatic Meet / Zoom links after connecting an account | Built, untested against the live services | `/teacher/integrations` |
| My Classes (Today / Upcoming / Past), Join button from 10 minutes before, join time recorded | Built | `/student/classes` |
| Status flow, cancel with reason, reschedule, no overlaps, past classes locked except the recording | Built | `/teacher/classes/[id]` |
| Reminders 1 hour and 10 minutes before; recordings; study material; calendar view | Built | `class-reminders` job, calendar on both class pages |

## Attendance (Section 17)

| Spec item | Status | Where |
| --- | --- | --- |
| Automatic on Join; teacher marks Present / Late / Absent / Excused | Built | `/teacher/classes/[id]` |
| Platform report from Zoom / Meet | Partly: Meet gives names, not emails, so matching is by name | `/teacher/classes/[id]` |
| QR code attendance | Built | QR on the class page; `/student/attendance/scan/[token]` |
| Leave requests; approved leave is Excused and not counted | Built | `/student/attendance`, `/teacher/leave-requests` |
| Reports for student, teacher (with Excel) and admin | Built | `/student/attendance`, `/teacher/attendance`, `/admin/attendance` |
| 48-hour teacher edit window, then admin only; every change logged | Built | `/admin/classes/[id]` for admin corrections |
| Low-attendance alerts to student and parent | Built | `low-attendance-alerts` job |

## Certificates (Section 15)

| Spec item | Status | Where |
| --- | --- | --- |
| Course Completion (optional attendance condition), Test Achievement, Merit (top 3), Participation | Built | issued automatically, or by hand on `/teacher/certificates` and `/admin/certificates` |
| Content: logo, title, name, course or test, dates or score and grade, teacher and signature, date, unique number, QR | Partly: names in Indic scripts print as boxes (Latin-only font) | `certificates/pdf.py` |
| Admin templates: layout, background, logo, colours, authorised signature; teacher signature upload | Built | `/admin/certificate-templates`, `/teacher/certificates` |
| My Certificates with PDF download and share link | Built | `/student/certificates` |
| Public verification by number or QR; admin revoke shows Revoked | Built | `/verify-certificate`, `/admin/certificates` |

## Fees and payments (Section 16)

| Spec item | Status | Where |
| --- | --- | --- |
| Monthly fee, optional one-time or per-class fee; fee attached on acceptance; admin commission | Built | `/teacher/profile`, Accept on `/teacher/bookings`, `/admin/settings` |
| Online payment through Razorpay; server-side verification and webhook | Built, untested against the live Razorpay service | `/student/fees` |
| Offline cash or bank transfer, marked by the teacher | Built | `/teacher/earnings` |
| Receipt PDF; payment history | Built | `/student/payments` |
| Monthly dues, reminders, overdue, late fee, optional pro-rata | Built | `fee-dues` and `fee-reminders` jobs |
| Refunds (full or partial) by admin | Built | `/admin/payments`, `/admin/refunds` |
| Teacher earnings, bank or UPI details verified by admin, payouts with statements | Partly: payouts are recorded by hand; no automatic bank transfer | `/teacher/earnings`, `/teacher/bank-details`, `/admin/payouts` |
| Admin finance dashboard with Excel export | Built | `/admin/finance` |
| GST invoices | Partly: one GST line, no CGST/SGST/IGST split | `/admin/settings` → GST |
| Optional block on classes and tests when fees are overdue | Built | setting `fees.block_after_overdue_days` |
| Same period never paid twice; card data never stored; permanent transaction log | Built | `ledger_entries` |

## Notifications, integrations and security (Sections 9, 10, 13)

| Spec item | Status | Where |
| --- | --- | --- |
| Every Section 9 event, in-app | Built | Notifications page in each area |
| Email and SMS copies | Built, untested against live SMTP or Twilio | `outbound_messages` + `deliver-messages` job |
| Cloud storage for documents and answer files | Partly: files are stored privately on the server's disk, not in cloud storage | `core/storage.py` |
| Hashed passwords, server validation, CSRF protection, private uploads, HTTPS-only cookies in production | Built | see ARCHITECTURE.md |
| Daily database backup | Built | `backup` service in `docker-compose.yml` |
| Privacy policy and terms of use | Drafts: fill in your details and have them reviewed | `/privacy`, `/terms` |
| Encrypted bank details; gateway keys only on the server; only Meet and Zoom links | Built | `core/crypto.py`, settings |

## Not from the spec document

Course sales (Section 18) was written separately. Its tables exist, but it has no screens or API yet.
