# HR Manager User Manual

> **Role:** HR Manager — human resources & payroll
> **Demo login:** `hr@gmail.com` / `Password@123`
> **URL:** https://campusos.haegl.in/

The HR Manager manages employees, leave types, leave applications, recruitments, salary structures,
payroll, payslips and HR reports.

---

## 1. Login

Open **https://campusos.haegl.in/** → **/login/** → enter `hr@gmail.com` and `Password@123`,
then click **Login**.

---

## 2. Dashboard

![HR Manager dashboard](images/hr_manager/dashboard.png)

- **TOTAL EMPLOYEES** — 8
- **OPEN POSITIONS** — 1
- **THIS MONTH PAYROLL** — ₹0.00
- Charts: **Employees by Department**, **Employees by Designation**
- **Pending Leave Requests** list (employee, leave type, dates, status)
  - Preeti P — Casual Leave — 10–11 Aug 2026 — Pending
  - Head of Department — Earned Leave — 15–17 Aug 2026 — Pending
  - Accountant Name — Casual Leave — 12 Aug 2026 — Pending
- **Recent Joinings** list

---

## 3. Full Menu Reference

| Sidebar group | Menu item | URL |
|---|---|---|
| Main | Dashboard | `/dashboard/` |
| Human Resources | My Leaves | `/my-leaves/` |
| Human Resources | Leave Types | `/hr/leave-types/` |
| Human Resources | Designations | `/hr/designations/` |
| Human Resources | Employees | `/hr/employees/` |
| Human Resources | Recruitments | `/hr/recruitments/` |
| Human Resources | Employee Documents | `/hr/documents/` |
| Payroll | Salary Structure | `/hr/salary-structure/` |
| Payroll | Payroll | `/hr/payroll/` |
| Payroll | Payslips | `/hr/payslips/` |
| Reports | HR Reports | `/hr/reports/` |
| Communication | Notifications | `/notifications/` |

---

## 4. Employees

> **Sidebar → Human Resources → Employees** (URL: `/hr/employees/`)

![Employees](images/hr_manager/employees.png)

- Lists all employees: Photo, **Employee ID** (e.g. `EMP20260008`), Name, Department, Designation,
  Type, **DOJ**, Status.
- Filters: Department, Designation, Type, Status.
- **Add New Employee** opens the employee creation form.
- **Create User Account** links an employee to a login account.

---

## 5. Leave Types

> **Sidebar → Human Resources → Leave Types** (URL: `/hr/leave-types/`)

![Leave types](images/hr_manager/leave_types.png)

- Summary cards: **3** Total Leave Types, **3** Active Types, **0** Carry Forward Enabled,
  **3** Paid Leave Types.
- Filters: Applicable To (All Employees / Faculty Only / Non-Faculty Only), Status.
- Table: Code, Name, Days, Applicable To, Carry Forward, Paid, Status, Actions.
  Demo rows: `SL` Sick Leave (12 days), `CL` Casual Leave (12 days), `EL` Earned Leave (20 days).
- **Add Leave Type** configures a new policy (name, code, days, paid flag, applicability).

---

## 6. Leave Management

> **Sidebar → Human Resources → Leave Management** (URL: `/hr/leaves/`)

![Leave management](images/hr_manager/leave_management.png)

- **Apply for Leave** opens your own leave application form.
- **My Leave Balance**: Casual Leave 10, Sick Leave 11, Earned Leave 19 (plus other configured types).
- **My Requests** and **Pending Approvals** tabs.
- Filters: Status (Pending / Approved / Rejected / Cancelled), Type.
- Table: Leave Type, From Date, To Date, Days, Reason, Status, Actions (e.g. **Cancel** pending requests).

---

## 7. Recruitments

> **Sidebar → Human Resources → Recruitments** (URL: `/hr/recruitments/`)

![Recruitments](images/hr_manager/recruitments.png)

- Lists job vacancies: Position, Department, Designation, Vacancies, Salary Range, Last Date, Status.
  Demo: `Assistant Professor - Mathematics · Arts · Assistant Professor · 2 · ₹30,000.00 - ₹45,000.00 · Open`.
- Filters: Status (Draft / Open / Closed / On Hold), Department.
- **Add Vacancy** publishes a new position.

---

## 8. Salary Structure

> **Sidebar → Payroll → Salary Structure** (URL: `/hr/salary-structure/`)

![Salary structure](images/hr_manager/salary_structure.png)

Two tabs: **Components** and **Structures**.

- **Salary Components** — earnings and deductions:
  - `HRA` House Rent Allowance — Earning — % of Basic — 40%
  - `BASIC` Basic Pay — Earning — Fixed
  - `DA` Dearness Allowance — Earning — % of Basic — 20%
  - `PF` Provident Fund — Deduction — % of Basic — 12%
  - `TAX` Income Tax — Deduction — Fixed — ₹500
- **Add Component** defines a new earning/deduction rule.
- **Structures** tab maps components to designations for a given academic year.

---

## 9. Payroll

> **Sidebar → Payroll → Payroll** (URL: `/hr/payroll/`)

![Payroll](images/hr_manager/payroll.png)

- Filters: **Month**, **Year**, **Academic Year**, **Department**.
- Actions: **Generate Payroll**, **Process Selected**, **Pay Selected**.
- Table: Employee ID, Name, Designation, Basic Pay, Earnings, Deductions, Net Salary, Status.
  Example row: `EMP20260008 · Human Resource Manager · HR Manager · ₹32,000.00 · ₹48,000.00 ·
  ₹4,340.00 · ₹43,660.00 · Draft`.
- Demo payroll months: **July 2026 (Paid)** and **August 2026 (Draft)** for all employees.

---

## 10. Payslips

> **Sidebar → Payroll → Payslips** (URL: `/hr/payslips/`)

![Payslips](images/hr_manager/payslips.png)

- Filters: **Month**, **Year**; **Search** button.
- Table: Month/Year, Employee, Designation, Basic Pay, Earnings, Deductions, Net Salary, Status.
  Example: `July 2026 · Human Resource Manager · EMP20260008 · HR Manager · ₹32,000.00 ·
  ₹48,000.00 · ₹4,340.00 · ₹43,660.00 · Paid`.
- **View** opens the printable payslip; **Generate Payslips** generates payslips for processed payrolls.

---

## 11. HR Reports

> **Sidebar → Reports → HR Reports** (URL: `/hr/reports/`)

![HR reports](images/hr_manager/hr_reports.png)

HR analytics and reports (employee headcount, leave utilisation, payroll summary, etc.).

---

## 12. Employee Documents

> **Sidebar → Human Resources → Employee Documents** (URL: `/hr/documents/`)

Store and manage employee records such as appointment letters, ID cards, and certificates.

---

## 13. My Leaves

> **Sidebar → Human Resources → My Leaves** (URL: `/my-leaves/`)

Apply for your own leave and track your balance (Casual / Sick / Earned) and history.

---

## 14. Common Tasks — Quick Steps

**Add an employee**
1. **Human Resources → Employees** (`/hr/employees/`).
2. **Add New Employee** → fill details (designation, department, DOJ, type) → save.

**Create a leave type**
1. **Human Resources → Leave Types** (`/hr/leave-types/`).
2. **Add Leave Type** → name, code, days, paid flag, applicability → save.

**Approve a leave application**
1. **Human Resources → Leave Management** (`/hr/leaves/`).
2. Open the pending request → approve/reject.

**Post a vacancy**
1. **Human Resources → Recruitments** (`/hr/recruitments/`).
2. **Add Vacancy** → position, department, designation, vacancy count, salary range → save.

**Run the monthly payroll**
1. **Payroll → Payroll** (`/hr/payroll/`).
2. Select month/year → **Generate Payroll** → **Process Selected** → **Pay Selected**.

**Download a payslip**
1. **Payroll → Payslips** (`/hr/payslips/`).
2. Filter month/year → **Search** → **View** on the employee row.
