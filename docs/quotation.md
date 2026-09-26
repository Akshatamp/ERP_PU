# Quotation — Haegl CampusOS

**Annual Software Licence, Managed Hosting & Maintenance**

| | |
|---|---|
| **Reference No.** | HAEGL/QTN/CAMPUSOS/2026-001 |
| **Date of Issue** | 26 September 2026 |
| **Valid Until** | 25 December 2026 (90 days from issue) |
| **Contract Term** | 12 months from date of commencement, renewable annually |
| **Currency** | Indian Rupees (INR) |
| **Tax Treatment** | All amounts **exclusive of GST**. GST @ 18% applicable at 18% shall be levied on the taxable value and shown separately on the invoice. |

| | |
|---|---|
| **Vendor / Service Provider** | [Vendor Entity Name] [Registered Address] [GSTIN] |
| **Client** | [Client Institution Name] [Institution Address] [GSTIN] |
| **Prepared By** | [Name, Designation] |

---

## 1. Executive Summary

This quotation covers the supply, licensing, managed hosting, maintenance and support of **Haegl CampusOS** — a multi-tenant Campus ERP platform serving educational institutions. The platform comprises a web administration portal, a versioned REST API, and native Android/iOS mobile applications.

CampusOS is a **live, in-production system**, not a proposal. It covers the full institutional lifecycle from public admission through graduation, and is currently serving a student strength of **720 students**. All feature claims in Section 3 are drawn from the shipped codebase and are verifiable.

**Key characteristics:**

- **Multi-tenant by design** — institution-isolated data access enforced at the ORM layer, not the view layer.
- **Full role coverage** — nine distinct roles from platform administrator through to student, with module-level permission grants.
- **Complete financial lifecycle** — admissions through fee collection, scholarship award, refund processing and statutory reporting.
- **Multi-channel communication** — push notifications (Firebase Cloud Messaging), WhatsApp (Meta Cloud API) and email (SMTP) from a single notification engine.
- **Native mobile clients** — Flutter applications for Android and iOS.

---

## 2. Commercial Terms — Summary

| # | Particulars | Terms |
|---|---|---|
| 1 | **Licence Model** | Per named user, per annum, billed annually in advance |
| 2 | **Rate — Students** | **INR 300.00 per student per annum** |
| 3 | **Student Strength** | **720 students** (basis of this quotation) |
| 4 | **Rate — Faculty & Staff** | *To be confirmed (TBC) — see Section 8* |
| 5 | **Student Licence Value** | **INR 2,16,000.00 per annum** |
| 6 | **Total Contract Value (Year 1)** | **INR 2,16,000.00** + faculty/staff licences (TBC) |
| 7 | **Billing** | Annual, invoiced once at the start of each contract year |
| 8 | **Payment Terms** | 50% on signature of this Quotation; 50% on or before commencement of the sixth (6th) month |
| 9 | **Scaling** | Fee scales linearly with actual student strength. Mid-term additions are pro-rated for the balance of the term |
| 10 | **Price Validity** | 90 days from date of issue |

### 2.1 Year 1 Invoice Summary

| Description | Basis | Rate (INR) | Amount (INR) |
|---|---|---|---|
| Student Software Licences | 720 students | 300.00 / student / year | **2,16,000.00** |
| Faculty & Staff Software Licences | *TBC users* | *TBC* | *TBC* |
| | | **Subtotal (student licences)** | **2,16,000.00** |
| | | **Faculty & staff licences** | *TBC* |
| | | **Contract value, exclusive of GST** | *TBC* |
| | | GST @ 18% | *on taxable value* |
| | | **Total Payable, inclusive of GST** | *TBC* |

> **Note.** The Student Licence Value of **INR 2,16,000.00** is fixed and payable. The faculty and staff component remains marked *To be Confirmed* and is deliberately not estimated in this document. The final Contract Value will be issued on confirmation of the named faculty and staff count and the applicable per-seat rate (Section 8).

---

## 3. Scope of Licensed Software

The following feature groups are included in the licence. Each has been implemented and is available in the current release.

### 3.1 Platform Foundation

| Capability | Description |
|---|---|
| Multi-tenancy | Institution-level data isolation via a shared tenant-aware ORM manager. Queries fail closed when no tenant context is present, preventing cross-institution data leakage |
| Identity & Access | JWT authentication (24-hour access / 7-day refresh, token revocation), password reset, change password, device token registration |
| Role-Based Access Control | 9 roles — platform admin, super admin, principal, HOD, faculty, admin staff, accountant, HR manager, student. Per-module view/add/change/delete grants with bulk administration |
| Audit Trail | Every mutating action recorded with user, action, module, client IP, and before/after value diff |
| API Platform | Versioned REST API with interactive Swagger and ReDoc documentation |
| CORS & Static Delivery | Cross-origin access control and compressed static asset delivery for low-bandwidth networks |

### 3.2 Functional Modules

| # | Module | Key Capabilities |
|---|---|---|
| 1 | **Admissions** | Admission cycles; QR-code based public application portal (no login required); duplicate email/phone detection; applicant document upload; merit list preparation; Excel bulk import with preview and per-row error reporting; admissions statistics |
| 2 | **Enquiry** | Enquiry capture and lifecycle management; direct conversion of an enquiry into a formal admission application |
| 3 | **Academic Setup** | Academic years, departments, programmes, course years, sections, subject master, course-subject mapping, faculty-subject allocation, study material library; Excel import; automatic subject mirroring across course years; section seat-status tracking |
| 4 | **Student Lifecycle** | Student and parent records; admission cancellation; refund eligibility determination; subject registration; document upload, verification and download; leave applications with approval; **carry-forward of failed subjects** across promotions; enrolment status tracking; bulk import |
| 5 | **Enrolment** | Enrolment session windows; course enrolment; elective selection with approval workflow; enrolment fee collection; enrolment document submission |
| 6 | **Timetable** | Classroom and laboratory registry; time slot definitions; timetable structure per section; **Excel import with retained batch history** for audit and re-import; timetable publishing; views by section and by faculty; faculty conflict visibility |
| 7 | **Attendance** | Session-wise student attendance capture and approval; date-wise attendance register; student and cohort attendance summaries; defaulter list; month-wise reports; faculty daily self-attendance marking with daily and monthly reporting |
| 8 | **Assignments** | Assignment authoring and publishing; student submissions; faculty evaluation with **bulk evaluation**; approve/reject workflow; administrative bulk operations and submission statistics |
| 9 | **Examinations** | Exam type and schedule management; **hall ticket generation**; **seating arrangement** generation; invigilator assignment; bulk marks entry with a three-stage verify → approve → reject chain; marks verification queue for HOD and Principal |
| 10 | **Results & Grading** | Grade computation; result processing, verification and approval; **grade card generation, publication and PDF download**; student performance analytics; promotion processing and approval |
| 11 | **Fees & Finance** | Fee components and fee structures; bulk and per-student fee assignment; fee collection with **PDF receipt generation**; automatic receipt dispatch by email and WhatsApp; student fee summary; payment reminders; due-date reporting; daily collection and revenue reporting; scholarship management with award approval; refund initiation and processing with linkage protection on settled payments |
| 12 | **HR & Payroll** | Employee records with bulk import; designation registry; recruitment tracking; leave types, balances and history; leave applications with **configurable multi-level approval chains**; salary components and structures; **bulk payroll generation, processing and disbursement**; **PDF payslip generation**; employee document management; resignation workflow; clearance certificates; final settlement computation; performance review cycles |
| 13 | **Events** | Event creation with audience targeting by role, department or section; publish-time notification fan-out; per-user visibility enforcement |
| 14 | **Notifications** | Unified notification engine across four channels: in-app, push (Firebase Cloud Messaging), WhatsApp (Meta Cloud API) and email (SMTP); targeted audience resolution; per-user read/unread tracking and unread counts; outbound message logs; inbound WhatsApp webhook handling; device token registry |
| 15 | **Reports & Dashboards** | 9 role-specific dashboards; student statistics; attendance reporting; result analysis; HOD approval queues and department statistics; enrolment analytics by programme and semester |

### 3.3 Deliverables Provided

| Deliverable | Detail |
|---|---|
| Web Portal | Server-rendered responsive administration and user interface, 131 templates |
| REST API | Documented, versioned API consumed by the mobile clients |
| Android Application | Native Flutter application, published to Google Play |
| iOS Application | Native Flutter application |
| Role Manuals | 10 click-by-click user manuals (platform admin, super admin, principal, HOD, faculty, admin staff, accountant, HR manager, student) plus a public applicant guide |
| Process Documentation | 15-stage student lifecycle guide, carry-forward system specification, super admin assignment feature specification |

---

## 4. Technology Stack

### 4.1 Server Platform

| Layer | Technology |
|---|---|
| Web Framework | Django 5.2.16 |
| REST Framework | Django REST Framework 3.17.1 |
| Authentication | SimpleJWT (HS256) with token revocation and tenant-aware authentication backend |
| Database | MySQL 8 (`utf8mb4`) |
| API Documentation | drf-yasg (Swagger UI / ReDoc) |
| Query Filtering | django-filter with custom filter backends |
| Cross-Origin Control | django-cors-headers |
| PDF Generation | ReportLab — fee receipts, payslips, admission QR codes |
| Spreadsheet Engine | openpyxl — Excel import/export with reusable import framework |
| Image Processing | Pillow 12.2.0 |
| Push Notifications | Firebase Admin SDK 7.1.0 |
| Messaging | Meta WhatsApp Cloud API v17.0 (outbound + inbound webhook) |
| Email | Django SMTP with templated messaging (16 templates) |
| Static Delivery | WhiteNoise (compressed manifest storage) |
| Configuration | python-dotenv, PyYAML |

### 4.2 Client Platforms

| Platform | Technology |
|---|---|
| Web Frontend | Django Templates, Bootstrap 5, custom responsive CSS, vanilla JavaScript (8 modules), Chart.js 4.4.1, Font Awesome |
| Mobile | Flutter 3.41 / Dart 3.11 — Riverpod (state), go_router (navigation), Dio (networking), Flutter Secure Storage, Firebase Messaging, Flutter Local Notifications, connectivity_plus, file_picker, share_plus, intl |

### 4.3 Engineering Metrics

Verified against the current codebase:

| Metric | Count |
|---|---|
| Model classes | 84 (across 18 applications, including abstract bases) |
| Database migrations | 125 (across 17 applications) |
| API / view route definitions | 417 (124 root + 293 module) |
| Python modules | 377 |
| Web templates | 131 |
| Frontend JS / CSS assets | 106 |
| Mobile application source files (Dart) | 72 |
| Automated test cases | 333 (across 20 test suites) |

---

## 5. Annual Subscription — What Is Included

The annual fee covers the following for the full 12-month term:

| # | Inclusion | Detail |
|---|---|---|
| 1 | **Software Licence** | Right to use CampusOS for all named users in the categories and volumes stated in Section 2 |
| 2 | **Managed Hosting** | Provisioned compute, MySQL database, static asset delivery and TLS termination |
| 3 | **Backups** | Scheduled database backups with documented retention |
| 4 | **Monitoring** | Service availability monitoring and alerting on the production environment |
| 5 | **Security Updates** | Application and dependency security patches |
| 6 | **Bug Fixing** | Defect correction against the licensed feature scope |
| 7 | **Support** | Ticket-based support per the service levels in Section 7 |
| 8 | **Minor Upgrades** | Non-breaking enhancements, UI refinements and reporting additions delivered within the existing feature scope |
| 9 | **Documentation Updates** | Manuals and process guides kept current with the licensed scope |

---

## 6. Exclusions & Chargeable Extras

The following are **not** included in the annual fee and are quoted separately on request:

| # | Exclusion | Note |
|---|---|---|
| 1 | **New Feature Development** | Any capability not listed in Section 3.2, including new modules, new workflow variants and new report types |
| 2 | **Major Version Upgrades** | Architectural changes, framework version migrations, or database redesign |
| 3 | **Third-Party Usage Charges** | Meta WhatsApp conversation charges, Firebase (Spark/Blaze plan) charges, SMS gateway charges, and transactional email provider fees. These are billed by the respective providers and payable by the Client directly |
| 4 | **Application Store Fees** | Google Play and Apple App Store developer accounts and per-publication fees |
| 5 | **Data Migration** | Import of historical data from a legacy system into CampusOS |
| 6 | **On-Site Training** | Delivered at INR [TBC] per day plus travel and boarding, or via remote session at INR [TBC] per session |
| 7 | **Additional Institution Tenants** | Onboarding a further institution onto the platform |
| 8 | **White-Labelling** | Rebranding to a third-party mark, custom domain and design changes |
| 9 | **Hardware & Network** | Client-side servers, workstations, networking equipment, printers, scanners and biometric devices |
| 10 | **Client-Side Data Entry** | Manual entry of historical or bulk institutional records by the Client |
| 11 | **Statutory Compliance Customisation** | Region-specific statutory reporting, tax handling or regulatory filing requirements |

---

## 7. Service Levels

| Severity | Definition | Target Response | Target Resolution |
|---|---|---|---|
| **P1 — Critical** | Production service unavailable, or all users blocked | Within 2 business hours | Within 8 business hours |
| **P2 — High** | Major feature unusable for a user group, no viable workaround | Within 4 business hours | Within 2 business days |
| **P3 — Medium** | Feature impaired, workaround available | Within 1 business day | Within 5 business days |
| **P4 — Low** | Cosmetic defect, minor inconsistency, documentation gap | Within 3 business days | Next scheduled release |

**Support hours:** Monday to Saturday, 09:00 to 18:00 IST, excluding public holidays. P1 incidents outside support hours are acknowledged within 2 hours.

**Escalation:** P1 unresolved beyond the target resolution window escalates to the vendor's technical lead, then to the account manager.

**Uptime target:** 99.5% monthly availability of the production application, excluding scheduled maintenance announced at least 48 hours in advance and force majeure events.

---

## 8. Open Items — To Be Confirmed

The following remain outstanding and must be resolved before the final Contract Value can be issued. They are intentionally left unestimated in this document.

| # | Open Item | Impact | Owner |
|---|---|---|---|
| 1 | **Faculty & staff licence count** | Determines the number of billable non-student seats | Client |
| 2 | **Faculty & staff per-seat rate** | Determines the value of the faculty/staff licence line | Vendor & Client |
| 3 | **Named-user roster** | All users must be individually named and provisioned; no shared or anonymous logins | Client |
| 4 | **Contract commencement date** | Fixes the first annual term and the 50% mid-term payment date | Both |
| 5 | **On-site training requirement** | Determines the training line item in Section 6 | Client |

> **Interim billing position.** Pending confirmation of items 1 and 2, only the **Student Licence Value of INR 2,16,000.00** is contractually payable for Year 1. The faculty and staff component will be invoiced on a pro-rata basis from the date of its confirmation.

### 8.1 Alternative Staff Pricing

If the Client prefers a single uniform rate across all user categories, the per-seat rate of **INR 300.00 per annum** as stated for students applies identically to every named user, and the total is simply:

> **Total = (total named users, students + faculty + staff) × INR 300.00**

Under this model, a roster of *N* total named users yields an annual value of *N* × 300. This option is available at the Client's election and requires no further negotiation.

---

## 9. Assumptions & Client Dependencies

This quotation is valid on the following assumptions:

| # | Assumption |
|---|---|
| 1 | The Client provides and is responsible for the accuracy of all institutional data, including student records, faculty records, subject catalogues and fee structures |
| 2 | The Client appoints a single point of contact authorised to approve scope, report faults and validate deliverables |
| 3 | Third-party accounts and API credentials are provisioned by the Client at go-live: Firebase project, SMTP email service, Meta WhatsApp Business account, and MySQL hosting |
| 4 | The Client complies with the mobile application distribution terms of Google Play and the Apple App Store |
| 5 | Student strength at commissioning is 720, consistent with Section 2. Deviations are handled per item 9 of Section 2 |
| 6 | Client-side internet connectivity of adequate quality is available at each campus location |
| 7 | All users accept the named-user provisioning model in item 3 of Section 8 |

---

## 10. Technical Notes & Known Limitations

Disclosed for transparency, as they bear on scope definition:

| # | Note |
|---|---|
| 1 | **Mobile application role coverage** — The Android and iOS applications are built for the **Student** and **Faculty** roles. Users of other roles (principal, HOD, admin staff, HR, accounts) are directed to the web portal. Extending mobile coverage to further roles is a chargeable enhancement under Section 6, item 1 |
| 2 | **Administrative workflow extent** — Certain administrative functions are available on the web portal only. This is a deliberate design boundary, not a defect |
| 3 | **Pre-go-live security hardening** — The following items are addressed as part of standard onboarding and deployment configuration for the Client's environment, and are **not** defects in the licensed scope: production `DEBUG` mode must be disabled; the application secret key must be regenerated to a production value and rotated; the Android signing keystore currently present in the source tree must be rotated before store publication; CORS policy should be restricted from allow-all to the Client's domains |
| 4 | **Third-party library** — The admissions QR generation depends on the `qrcode` package, which is imported by the application. It is to be confirmed as present in the deployment environment during installation |
| 5 | **Data isolation** — Four models (`EventImage`, `DeviceToken`, `WhatsAppMessage`, `EmailMessage`) intentionally inherit the base model rather than the tenant-scoped base, as per-user device tokens and delivery logs are not institution-partitioned. Event image scoping is enforced at the view layer. To be verified during onboarding if strict per-tenant isolation of event imagery is required |
| 6 | **Uncovered environment variables** — The current `.env` template does not define the Firebase credential path or the site URL variable referenced by the settings module. These are to be supplied at deployment |

---

## 11. Payment Schedule

| Milestone | Percentage | Amount (INR) | Trigger |
|---|---|---|---|
| **M1 — Advance** | 50% | 1,08,000.00 | On signature of this Quotation and issue of Purchase Order |
| **M2 — Mid-term** | 50% | 1,08,000.00 | On or before the commencement of the 6th contract month |
| | **Total** | **2,16,000.00** | *Exclusive of GST; faculty/staff licences invoiced separately per Section 8* |

**Terms:**
- Invoices are payable within 15 days of issue.
- GST is charged at the prevailing rate on the taxable value and shown separately.
- Payments shall be made by bank transfer to the account details notified by the vendor.
- The vendor may suspend service on 30 days' written notice if undisputed amounts remain unpaid beyond 30 days from invoice date.

---

## 12. Renewal & Termination

| # | Term | Detail |
|---|---|---|
| 1 | **Renewal** | The subscription renews annually on mutual agreement. Fees are subject to revision at renewal, with 60 days' notice of any change |
| 2 | **Auto-Renewal** | Absent written objection 30 days before term expiry, the subscription renews on the same terms |
| 3 | **Termination for Convenience** | Either party may terminate on 60 days' written notice. Fees paid for the elapsed period are non-refundable |
| 4 | **Termination for Cause** | Either party may terminate immediately on material breach that remains uncured 30 days after written notice |
| 5 | **Data on Termination** | The Client's data remains available for export for 30 days following termination, after which the Vendor may delete it |
| 6 | **Access Continuity** | The production environment remains available to the Client until the end of the paid term regardless of renewal status |

---

## 13. Acceptance

The scope described in Section 3 is deemed accepted upon:

1. Execution of this Quotation and issue of a Purchase Order;
2. Payment of the advance as per Section 11;
3. Confirmation of the faculty and staff licence count as per Section 8; and
4. Written confirmation of go-live.

---

## 14. Signatures

**For the Vendor / Service Provider**

| | |
|---|---|
| Name | |
| Designation | |
| Signature | |
| Date | |
| Seal | |

**For the Client**

| | |
|---|---|
| Name | |
| Designation | |
| Signature | |
| Date | |
| Seal | |

---

### Document Control

| Field | Value |
|---|---|
| Quotation reference | HAEGL/QTN/CAMPUSOS/2026-001 |
| Product | Haegl CampusOS |
| Version | 1.0 |
| Issued | 26 September 2026 |
| Valid until | 25 December 2026 |
| Application reference | `github.com/Nikhitabattur/ERP-Software-PUC` |
| Production endpoint | `campusos.haegl.in` |
| Prepared by | [Name], [Designation] |
| Approved by | [Name], [Designation] |
