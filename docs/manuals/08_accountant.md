# Accountant User Manual

> **Role:** Accountant — finance & accounts staff
> **Demo login:** `accountant@impulseerp.com` / `Password@123`
> **URL:** https://campusos.haegl.in/

The Accountant manages the complete fee lifecycle: fee structures, fee assignment, fee collection,
fee summaries, refunds, and fee reports.

---

## 1. Login

Open **https://campusos.haegl.in/** → **/login/** → enter `accountant@impulseerp.com` and `Password@123`,
then click **Login**.

---

## 2. Dashboard

![Accountant dashboard](images/accountant/dashboard.png)

- **TODAY'S COLLECTION** — ₹13,20,000.00
- **MONTHLY COLLECTION** — ₹13,20,000.00
- **OUTSTANDING FEES** — ₹23,10,000.00
- **PENDING REFUNDS** — 0
- Charts: **Revenue Trend (Last 6 Months)**, **Paid vs Outstanding**
- Panels: **Recent Payments**, **Pending Refunds**

---

## 3. Full Menu Reference

| Sidebar group | Menu item | URL |
|---|---|---|
| Main | Dashboard | `/dashboard/` |
| Fee Management | Fee Structure | `/fees/structure/` |
| Fee Management | Fee Assignment | `/fees/assign/` |
| Fee Management | Fee Collection | `/fees/collect/` |
| Fee Management | Fee Summary | `/fees/summary/` |
| Fee Management | Refunds | `/fees/refunds/` |
| Fee Management | Fee Reports | `/fees/reports/` |
| Communication | Notifications | `/notifications/` |
| HR | My Leaves | `/my-leaves/` |

---

## 4. Fee Structure

> **Sidebar → Fee Management → Fee Structure** (URL: `/fees/structure/`)

![Fee structure](images/accountant/fee_structure.png)

Two tabs: **Fee Components** and **Fee Structures**.

- **Fee Components** — the building blocks of fees. Each component has a **Code**, **Name**, **Type**
  (mandatory / refundable), **Description**, **Status** and actions.
  Demo components: `TUITION1` Tuition Fee1, `LAB1` Laboratory Fee, `SPORTS1` Sports & Cultural,
  `CAUTION` Caution Deposit, `ADM1` Admission Fee.
- **Add Component** creates a new component (code, name, type, amount, optional description).

---

## 5. Fee Assignment

> **Sidebar → Fee Management → Fee Assignment** (URL: `/fees/assign/`)

![Fee assignment](images/accountant/fee_assignment.png)

Assign fee structures to students:

1. Select **Academic Year**, **Department**, **Program**, **Year**.
2. Click **Load Students**.
3. Assign the applicable fee structure to each student (or to the selected batch) and save.

---

## 6. Fee Collection

> **Sidebar → Fee Management → Fee Collection** (URL: `/fees/collect/`)

![Fee collection](images/accountant/fee_collection.png)

- **Search** for a student (by name / student ID / receipt number).
- Open the student's fee record to see the amounts due per component.
- Collect the payment, choose the payment mode, and save — the system generates a **receipt**
  (e.g. `REC-20260006`) and updates the fee balance.

---

## 7. Fee Summary

> **Sidebar → Fee Management → Fee Summary** (URL: `/fees/summary/`)

![Fee summary](images/accountant/fee_summary.png)

- **Search** for a student to see their complete fee picture: total assigned (this year), total paid,
  previous-year pending, **total balance due**, total refunded.
- Includes a carried-forward breakdown, year-wise details, and the per-component list with due dates
  and paid amounts.

---

## 8. Refunds

> **Sidebar → Fee Management → Refunds** (URL: `/fees/refunds/`)

![Refunds](images/accountant/refunds.png)

- Lists refund requests: **Student**, **Receipt No** (e.g. `REC-20260006`), **Refund Amount**,
  **Reason**, **Status**, and a **Process** action.
- **Request Refund** creates a new refund request (e.g. withdrawal after the 1st term).
- Statuses: Pending / Approved / Processed / Rejected.

---

## 9. Fee Reports

> **Sidebar → Fee Management → Fee Reports** (URL: `/fees/reports/`)

![Fee reports](images/accountant/fee_reports.png)

Management reports on collections and outstanding fees, used for daily and monthly reconciliation.

---

## 10. My Leaves

> **Sidebar → HR → My Leaves** (URL: `/my-leaves/`)

![My leaves](images/accountant/my_leaves.png)

Apply for your own leave and view your leave balance and history (Casual / Sick / Earned).

---

## 11. Common Tasks — Quick Steps

**Collect a fee payment**
1. **Fee Management → Fee Collection** (`/fees/collect/`).
2. Search the student → select components → enter payment mode → save (receipt is generated).

**Check a student's dues**
1. **Fee Management → Fee Summary** (`/fees/summary/`) → search the student.

**Process a refund**
1. **Fee Management → Refunds** (`/fees/refunds/`) → **Process** on the pending request.
