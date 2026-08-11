# Haegl CampusOS User Manual

## 1. Introduction

### Welcome & Purpose of the Manual
Welcome to the Haegl CampusOS User Manual. This guide is designed to help you navigate and effectively use all features of our comprehensive campus management system. This manual is organized by **role-based scenarios** following the complete student lifecycle from initial enquiry to becoming an alumni, showing exactly what each role does at every stage.

### What is Haegl CampusOS?
Haegl CampusOS is a complete Enterprise Resource Planning (ERP) solution designed specifically for educational institutions. It streamlines and automates academic, administrative, financial, and human resource operations, providing a unified platform for managing the entire campus ecosystem.

### Who Should Use This Manual?
This manual is intended for:
- **Super Admins** - System administrators managing the entire platform
- **Principals** - Institutional leadership overseeing operations
- **Heads of Department (HODs)** - Departmental academic management
- **Faculty** - Teachers handling classes, attendance, and evaluations
- **Students** - Learners accessing academic resources and information
- **Admin Staff** - Administrative personnel managing day-to-day operations
- **Accountants** - Financial staff managing fees and payroll
- **HR Managers** - Human resource personnel managing employee lifecycle

### How This Manual is Organized
Unlike traditional module-based manuals, this guide follows the **Student Lifecycle Approach**:
- **Stage 1: Enquiry & Lead Management** - First point of contact
- **Stage 2: Admission Process** - Application and selection
- **Stage 3: Enrollment & Onboarding** - Registration and orientation
- **Stage 4: Academic Management** - Day-to-day academic operations
- **Stage 5: Examinations & Evaluation** - Testing and assessment
- **Stage 6: Results & Promotion** - Grading and progression
- **Stage 7: Fee Management** - Financial operations
- **Stage 8: Graduation & Alumni** - Completion and beyond

For each stage, you'll find:
- **Scenario Examples** - Real-world situations
- **Role-Specific Actions** - What each role does
- **Step-by-Step Workflows** - Detailed instructions

---

## 2. Getting Started

### System Requirements
- **Web Browser:** Google Chrome (recommended), Mozilla Firefox, Microsoft Edge, or Safari (latest versions)
- **Internet Connection:** Stable broadband connection for optimal performance
- **Screen Resolution:** 1366x768 or higher recommended
- **JavaScript:** Must be enabled in your browser

### Installation & Setup (For Self-Hosted Deployment)

#### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)
- Git (for cloning the repository)

#### Installation Steps
1. **Clone the Repository**
   ```bash
   git clone <repository-url>
   cd ERP-Software-PUC
   ```

2. **Create a Virtual Environment**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On Linux/Mac:
   source venv/bin/activate
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run Database Migrations**
   ```bash
   python manage.py migrate
   ```

5. **Seed Initial Admin Account**
   ```bash
   python seed_admin.py
   ```
   This creates a super admin account with:
   - **Email:** admin@collegeerp.com
   - **Password:** Admin@12345

6. **Start the Development Server**
   ```bash
   python manage.py runserver
   ```

7. **Access the Application**
   Open your browser and navigate to: `http://127.0.0.1:8000`

### Creating an Account / First-Time Login

#### For Administrators
1. Navigate to the login page at `/login/`
2. Enter your admin credentials (provided by your system administrator)
3. Click **Login**
4. You will be redirected to the Dashboard

#### For Faculty, Staff, and Students
1. Contact your institution's administrator to create your account
2. Once your account is created, you will receive login credentials via email
3. Navigate to `/login/`
4. Enter your email and password
5. Click **Login**
6. On first login, you may be prompted to change your password

[Screenshot: Login screen]

---

## 3. Navigation & Interface Overview

### Main Layout Components

#### Sidebar Navigation
The left sidebar provides access to all modules based on your role and permissions. Menu items include:
- **Dashboard** - Overview of statistics and activities
- **User Management** - Manage users, roles, and permissions
- **Academic** - Academic years, departments, programs, subjects
- **Students** - Student records and management
- **Timetable** - Class schedules and resource allocation
- **Attendance** - Attendance marking and reports
- **Assignments** - Assignment creation and submission tracking
- **Examinations** - Exam schedules, marks entry, hall tickets
- **Results** - Grade cards and result analysis
- **Fees** - Fee structure, collection, and reports
- **HR** - Employee management, leaves, payroll
- **Notifications** - System announcements and alerts
- **Reports** - Comprehensive reporting module
- **Audit Logs** - System activity tracking

[Screenshot: Sidebar navigation]

#### Header Bar
The top header contains:
- **Hamburger Menu** - Toggle sidebar on mobile devices
- **Breadcrumb Navigation** - Shows your current location
- **Notification Bell** - Displays unread notifications
- **User Dropdown** - Access profile, change password, logout

[Screenshot: Header bar with user dropdown]

#### Main Content Area
The central area displays the active module's content, including:
- Page headers with titles and descriptions
- Action buttons (Create, Edit, Delete, Export, Print)
- Data tables with sorting and filtering
- Forms for data entry
- Charts and visualizations

[Screenshot: Main content area example]

---

## 4. Student Lifecycle: Role-Based Workflows

This section guides you through the complete student journey from enquiry to alumni, showing exactly what each role does at every stage.

---

### Stage 1: Enquiry & Lead Management

#### Scenario Example
**Rahul Sharma**, a 12th-grade student, visits your institution's website and fills out an enquiry form asking about B.Tech Computer Science program. He wants to know about eligibility, fees, and admission dates.

#### Role-Specific Actions

##### Admin Staff - Managing Enquiries
1. **Receive Enquiry Notification**
   - Navigate to **Notifications**
   - Click on the new enquiry notification
   - View Rahul's enquiry details

2. **Record the Enquiry**
   - Navigate to **Enquiry**
   - Click **Add Enquiry**
   - Fill in details:
     - Student Name: Rahul Sharma
     - Contact: +91-9876543210
     - Email: rahul.sharma@email.com
     - Program Interested: B.Tech Computer Science
     - Enquiry Source: Website
     - Status: New
   - Click **Save**

3. **Follow Up**
   - Navigate to **Enquiry** list
   - Find Rahul's enquiry
   - Click **Follow Up**
   - Add notes: "Called student, provided program details"
   - Update status to "Contacted"
   - Set next follow-up date

[Screenshot: Enquiry form]

##### Principal - Monitoring Enquiry Trends
1. **View Enquiry Dashboard**
   - Navigate to **Dashboard**
   - View enquiry statistics
   - Check enquiry trends by program

2. **Review Conversion Rates**
   - Navigate to **Reports**
   - Select "Enquiry Reports"
   - View conversion from enquiry to admission
   - Identify programs needing marketing focus

##### Super Admin - Configuring Enquiry Settings
1. **Configure Enquiry Form Fields**
   - Navigate to **Institutions**
   - Edit institution settings
   - Configure custom enquiry fields
   - Click **Save**

---

### Stage 2: Admission Process

#### Scenario Example
Rahul decides to apply for admission. The admission cycle for 2024-25 is open. He submits his application online with documents.

#### Role-Specific Actions

##### Admin Staff - Processing Applications
1. **Create Admission Cycle**
   - Navigate to **Admissions** → **Admission Cycles**
   - Click **Add Cycle**
   - Fill in:
     - Cycle Name: "2024-25 Admissions"
     - Start Date: 01-04-2024
     - End Date: 30-06-2024
     - Programs: Select B.Tech Computer Science
   - Click **Publish**

[Screenshot: Admission cycle creation]

2. **Review Application**
   - Navigate to **Admissions** → **Applications**
   - Find Rahul's application
   - Click **Review**
   - Verify:
     - Personal details
     - Academic records (10th, 12th marks)
     - Uploaded documents (mark sheets, ID proof)
   - Click **Approve** or **Request Documents**

[Screenshot: Application review interface]

3. **Schedule Interview/Entrance Test**
   - If required, click **Schedule Interview**
   - Select date, time, and venue
   - Send notification to student
   - Click **Save**

4. **Final Admission Decision**
   - After interview/test, navigate back to application
   - Click **Make Decision**
   - Select status: "Selected" or "Rejected"
   - Add remarks
   - Click **Submit**

[Screenshot: Admission decision interface]

##### HOD - Academic Verification
1. **Verify Academic Credentials**
   - Navigate to **Admissions** → **Applications**
   - Filter by department
   - Review academic records of applicants
   - Verify eligibility criteria
   - Add academic recommendation notes

2. **Approve Department Quota**
   - For department-specific seats
   - Review applications under department quota
   - Approve based on merit and criteria
   - Submit recommendations to Principal

##### Principal - Final Approval
1. **Review Selected Candidates**
   - Navigate to **Admissions** → **Applications**
   - Filter by status "Selected by HOD"
   - Review each candidate
   - Click **Final Approve** for deserving candidates

2. **Generate Merit List**
   - Navigate to **Reports**
   - Select "Admission Reports"
   - Generate merit list
   - Click **Publish** to display on website

[Screenshot: Merit list generation]

##### Student - Submitting Application
1. **Access Public Admission Portal**
   - Navigate to `/apply-now/`
   - Select admission cycle
   - Click **Start Application**

2. **Fill Application Form**
   - Enter personal details
   - Enter academic history
   - Select program preference
   - Upload documents:
     - 10th Mark Sheet
     - 12th Mark Sheet
     - ID Proof
     - Photograph
   - Click **Submit**

[Screenshot: Public admission form]

3. **Track Application Status**
   - Use application number to login
   - View current status
   - Check for document requests
   - Download admit card if interview scheduled

---

### Stage 3: Enrollment & Onboarding

#### Scenario Example
Rahul has been selected for admission. He now needs to complete enrollment, pay fees, and get officially registered as a student.

#### Role-Specific Actions

##### Admin Staff - Enrollment Process
1. **Convert Application to Student**
   - Navigate to **Admissions** → **Applications**
   - Find Rahul's approved application
   - Click **Enroll Student**
   - System redirects to student creation form
   - Verify pre-filled details from application
   - Assign:
     - Enrollment Number: 2024CS001
     - Roll Number: 24CS001
     - Section: A
     - Academic Year: 2024-25
   - Click **Save**

[Screenshot: Enrollment form]

2. **Verify Student Profile**
   - Navigate to **Students**
   - Find Rahul's record
   - Verify all details are correct
   - Ensure enrollment number and roll number are assigned

##### Accountant - Fee Collection
1. **Assign Fee Structure**
   - Navigate to **Fees** → **Assign Fees**
   - Select Rahul's name
   - Select fee structure: "B.Tech First Year Fees"
   - View breakdown:
     - Tuition Fee: ₹50,000
     - Lab Fee: ₹10,000
     - Exam Fee: ₹5,000
     - Total: ₹65,000
   - Click **Assign**

[Screenshot: Fee assignment]

2. **Collect Admission Fee**
   - Navigate to **Fees** → **Fee Collection**
   - Select Rahul
   - View pending fees
   - Enter payment amount: ₹65,000
   - Select payment mode: "Online Transfer"
   - Enter transaction details
   - Click **Collect**
   - Generate and print receipt

[Screenshot: Fee collection]

##### HR Manager - Assign Mentor
1. **Assign Faculty Mentor**
   - Navigate to **Students** → Rahul's profile
   - Click **Assign Mentor**
   - Select faculty member as mentor
   - Click **Save**

##### Student - Onboarding Tasks
1. **Login to Student Portal**
   - Use credentials sent via email
   - Login at `/login/`
   - Change password on first login

2. **Complete Profile**
   - Navigate to **Profile**
   - Update personal information
   - Upload recent photograph
   - Add emergency contact
   - Click **Save**

3. **View Timetable**
   - Navigate to **Timetable** → **View Timetable**
   - Select class and section
   - View and download weekly schedule

[Screenshot: Student dashboard]

4. **Access Study Materials**
   - Navigate to **Academic** → **Study Materials**
   - View subject-wise materials
   - Download syllabus and reference materials

---

### Stage 4: Academic Management (Day-to-Day Operations)

#### Scenario Example
Rahul is now a regular student attending classes. The semester is in progress with daily lectures, assignments, and attendance tracking.

#### Role-Specific Actions

##### Faculty - Teaching Activities

**Scenario: Professor Mehta teaches "Data Structures" to Rahul's class**

1. **Mark Daily Attendance**
   - Navigate to **Attendance** → **Mark Attendance**
   - Select date: Today
   - Select subject: Data Structures
   - Select class: B.Tech CS - Sem 2 - Sec A
   - Student list loads
   - Mark Rahul as **Present**
   - Mark absent students
   - Add remarks if needed
   - Click **Submit**

[Screenshot: Attendance marking]

2. **Create Assignment**
   - Navigate to **Assignments** → **Create Assignment**
   - Enter details:
     - Title: "Binary Tree Implementation"
     - Subject: Data Structures
     - Class: B.Tech CS - Sem 2 - Sec A
     - Due Date: 15-10-2024
     - Maximum Marks: 20
     - Description: "Implement binary tree operations in Python"
   - Attach reference document
   - Click **Publish**

[Screenshot: Assignment creation]

3. **Upload Study Materials**
   - Navigate to **Academic** → **Study Materials**
   - Click **Add Material**
   - Select subject: Data Structures
   - Upload lecture notes
   - Upload presentation slides
   - Add video link if available
   - Click **Save**

4. **Grade Assignment Submissions**
   - Navigate to **Assignments**
   - Click on "Binary Tree Implementation"
   - Click **Submissions** tab
   - View Rahul's submission
   - Download and review code
   - Enter marks: 18/20
   - Add feedback: "Good implementation, improve error handling"
   - Click **Submit Grade**

[Screenshot: Grading interface]

##### HOD - Department Oversight

**Scenario: Dr. Patel is HOD of Computer Science Department**

1. **Monitor Faculty Performance**
   - Navigate to **Reports** → **HR Reports**
   - Select "Faculty Performance Report"
   - Filter by Computer Science Department
   - View:
     - Classes conducted vs scheduled
     - Assignment completion rates
     - Student feedback scores
   - Identify areas needing improvement

2. **Review Curriculum Progress**
   - Navigate to **Academic** → **Subjects**
   - View all CS department subjects
   - Check syllabus coverage status
   - Identify lagging subjects
   - Discuss with concerned faculty

3. **Approve Faculty Leave Requests**
   - Navigate to **HR** → **Leave Approval**
   - View pending requests from CS faculty
   - Click **Review** on Professor Mehta's leave request
   - Check if substitute arrangements are made
   - Approve or reject with remarks

[Screenshot: Leave approval]

##### Student - Learning Activities

**Scenario: Rahul's daily academic routine**

1. **Check Today's Classes**
   - Login to student portal
   - Navigate to **Dashboard**
   - View "Today's Classes" widget
   - See: Data Structures at 9:00 AM, Room 301

2. **View Attendance Status**
   - Navigate to **Attendance** → **My Attendance**
   - View overall attendance: 85%
   - View subject-wise attendance
   - Check if any defaulters warning

3. **Submit Assignment**
   - Navigate to **Assignments**
   - Find "Binary Tree Implementation"
   - Click **Submit**
   - Upload Python file
   - Add notes if needed
   - Click **Submit Assignment**

[Screenshot: Assignment submission]

4. **Access Study Materials**
   - Navigate to **Academic** → **Study Materials View**
   - Select Data Structures
   - Download today's lecture notes
   - Watch recorded lecture if available

5. **Apply for Leave**
   - Navigate to **Leaves**
   - Click **Apply for Leave**
   - Select leave type: Medical
   - Select dates: 20-10-2024 to 22-10-2024
   - Upload medical certificate
   - Click **Submit**

[Screenshot: Student leave application]

##### Admin Staff - Support Activities

1. **Manage Classroom Allocation**
   - Navigate to **Timetable** → **Classrooms**
   - Add new classroom if needed
   - Update classroom capacity
   - Mark maintenance issues

2. **Handle Student Grievances**
   - Navigate to **Notifications**
   - View student complaints
   - Forward to concerned department
   - Track resolution

---

### Stage 5: Examinations & Evaluation

#### Scenario Example
Mid-semester examinations are approaching. The examination department needs to schedule exams, generate hall tickets, and coordinate the entire process.

#### Role-Specific Actions

##### Admin Staff - Examination Coordination

1. **Create Exam Schedule**
   - Navigate to **Examinations** → **Exam Schedule**
   - Click **Create Schedule**
   - Enter details:
     - Exam Name: "Mid-Semester Examination"
     - Exam Type: Mid-Term
     - Academic Year: 2024-25
     - Semester: 2
     - Start Date: 01-11-2024
     - End Date: 15-11-2024
   - Add subjects with dates:
     - Data Structures: 02-11-2024, 9:00 AM
     - Database Systems: 04-11-2024, 9:00 AM
     - Computer Networks: 06-11-2024, 9:00 AM
   - Click **Publish**

[Screenshot: Exam schedule creation]

2. **Generate Hall Tickets**
   - Navigate to **Examinations** → **Hall Tickets**
   - Select exam: Mid-Semester Examination
   - Select class: B.Tech CS - Sem 2 - Sec A
   - Click **Generate Hall Tickets**
   - Preview Rahul's hall ticket
   - Click **Print All** or print individual

[Screenshot: Hall ticket]

3. **Arrange Seating**
   - Navigate to **Examinations** → **Seating**
   - Select exam and venue
   - View classroom capacity
   - Assign students to rooms:
     - Room 301: Students 1-30
     - Room 302: Students 31-60
   - Assign seat numbers
   - Click **Save Arrangement**

[Screenshot: Seating arrangement]

##### HOD - Exam Preparation

1. **Verify Question Paper Readiness**
   - Meet with subject faculty
   - Confirm question paper preparation
   - Ensure moderation is complete
   - Submit to examination cell

2. **Assign Invigilators**
   - Navigate to **HR** → **Employees**
   - View available faculty
   - Assign invigilation duties:
     - Professor Mehta: Data Structures exam
     - Professor Singh: Database Systems exam
   - Communicate schedule to faculty

##### Faculty - Examination Duties

**Scenario: Professor Mehta is invigilating Data Structures exam**

1. **Conduct Examination**
   - Arrive at exam hall 30 minutes early
   - Verify student identity using hall tickets
   - Distribute question papers
   - Monitor examination
   - Handle any issues (malpractice, medical emergency)

2. **Collect Answer Sheets**
   - Collect answer sheets after exam
   - Verify count matches attendance
   - Seal and submit to examination cell

3. **Enter Marks**
   - After evaluation, navigate to **Examinations** → **Marks Entry**
   - Select exam: Mid-Semester
   - Select subject: Data Structures
   - Student list loads
   - Enter Rahul's marks: 38/50
   - Enter all student marks
   - Click **Save**
   - Click **Submit for Verification**

[Screenshot: Marks entry]

4. **HOD Verification**
   - HOD navigates to **Examinations** → **Marks Verification**
   - View submitted marks
   - Verify for any anomalies
   - Approve or request re-verification
   - Click **Final Approve**

##### Student - Taking Examinations

**Scenario: Rahul appears for Data Structures exam**

1. **Download Hall Ticket**
   - Navigate to **Examinations** → **Hall Tickets**
   - Select exam
   - Download and print hall ticket

2. **Check Exam Schedule**
   - Navigate to **Dashboard**
   - View exam schedule widget
   - Note: Data Structures on 02-11-2024, 9:00 AM, Room 301

3. **Appear for Exam**
   - Arrive at exam center with hall ticket and ID
   - Find assigned seat
   - Appear for examination

4. **View Marks After Declaration**
   - Navigate to **Results** → **My Results**
   - View Data Structures marks: 38/50
   - Download mark sheet

---

### Stage 6: Results & Promotion

#### Scenario Example
Mid-semester results are declared. Now the system needs to process grade cards, analyze performance, and determine promotion eligibility.

#### Role-Specific Actions

##### Admin Staff - Result Processing

1. **Generate Grade Cards**
   - Navigate to **Results** → **Grade Cards**
   - Select exam: Mid-Semester Examination
   - Select class: B.Tech CS - Sem 2 - Sec A
   - Click **Generate**
   - Preview Rahul's grade card:
     - Data Structures: 38/50 (B+)
     - Database Systems: 42/50 (A)
     - Computer Networks: 35/50 (B)
     - SGPA: 8.2
   - Click **Print** or **Download PDF**

[Screenshot: Grade card]

2. **Publish Results**
   - Navigate to **Results** → **Grade Cards**
   - After verification, click **Publish Results**
   - Students can now view results
   - Send notification to all students

##### HOD - Performance Analysis

1. **Analyze Class Performance**
   - Navigate to **Results** → **Analysis**
   - Select exam and class
   - View statistics:
     - Pass percentage: 92%
     - Average marks: 38.5/50
     - Highest: 48/50
     - Lowest: 22/50
   - Identify weak subjects
   - Plan remedial classes if needed

[Screenshot: Result analysis]

2. **Identify Defaulters**
   - Navigate to **Results** → **Analysis**
   - View failure list
   - Identify students with backlogs
   - Counsel students and parents
   - Plan special coaching

##### Principal - Overall Review

1. **Department-wise Performance**
   - Navigate to **Reports** → **Academic Reports**
   - Generate "Department Performance Report"
   - Compare all departments
   - Identify best and worst performing departments
   - Call for review meetings

2. **Faculty Performance Review**
   - Correlate student performance with faculty
   - Identify faculty whose students perform well
   - Recognize and reward outstanding faculty

##### Student - Viewing Results

1. **Check Results**
   - Navigate to **Results** → **My Results**
   - View all subject marks
   - View overall grade and SGPA
   - Download grade card

2. **Apply for Revaluation (if needed)**
   - If unsatisfied with marks
   - Navigate to **Results** → **Revaluation**
   - Select subject
   - Pay revaluation fee
   - Submit application
   - Track revaluation status

##### Admin Staff - Promotion Processing

**Scenario: End of academic year, processing promotions**

1. **Check Promotion Eligibility**
   - Navigate to **Results** → **Promotions**
   - Select academic year: 2024-25
   - Select semester: 2
   - System calculates eligibility based on:
     - Attendance ≥ 75%
     - No backlog in more than 2 subjects
     - SGPA ≥ 6.0
   - View list of eligible and ineligible students

2. **Process Promotions**
   - Review eligible students
   - Click **Approve Promotions**
   - System promotes students to next semester
   - Assign new sections if needed
   - Generate promotion letters

[Screenshot: Promotion processing]

3. **Handle Detained Students**
   - View list of detained students
   - Generate detention letters
   - Communicate with parents
   - Plan remedial measures

---

### Stage 7: Fee Management (Ongoing)

#### Scenario Example
Throughout the academic year, fee collection continues. This includes semester fees, exam fees, and other academic charges.

#### Role-Specific Actions

##### Accountant - Fee Operations

1. **Create Fee Structure**
   - Navigate to **Fees** → **Fee Structure**
   - Click **Add Structure**
   - Enter:
     - Name: "B.Tech Second Semester Fees"
     - Tuition Fee: ₹50,000
     - Lab Fee: ₹10,000
     - Exam Fee: ₹2,000
     - Total: ₹62,000
   - Select applicable program and semester
   - Set due dates
   - Click **Save**

[Screenshot: Fee structure]

2. **Assign Fees to Class**
   - Navigate to **Fees** → **Assign Fees**
   - Select class: B.Tech CS - Sem 2
   - Select fee structure
   - Click **Assign to All Students**
   - System assigns fees to all 60 students

3. **Collect Individual Fees**
   - Navigate to **Fees** → **Fee Collection**
   - Search for student: Rahul Sharma
   - View pending fees: ₹62,000
   - Student pays ₹30,000
   - Enter amount: ₹30,000
   - Select payment mode: Cheque
   - Enter cheque details
   - Click **Collect**
   - Generate receipt

[Screenshot: Fee collection]

4. **Send Fee Reminders**
   - Navigate to **Fees** → **Summary**
   - View defaulters list
   - Select students with pending fees
   - Navigate to **Notifications**
   - Send reminder to defaulters
   - Set priority: High

5. **Manage Scholarships**
   - Navigate to **Fees** → **Scholarships**
   - Click **Add Scholarship**
   - Enter:
     - Name: "Merit Scholarship"
     - Type: 50% fee waiver
     - Eligibility: SGPA ≥ 9.0
   - Click **Save**
   - Assign to eligible students
   - Adjust their fee structure

[Screenshot: Scholarship management]

6. **Process Refunds**
   - If student leaves mid-semester
   - Navigate to **Fees** → **Refunds**
   - Select student
   - Calculate pro-rata refund
   - Get approval from Principal
   - Process refund
   - Generate refund voucher

##### Principal - Financial Oversight

1. **Review Fee Collection Reports**
   - Navigate to **Reports** → **Fee Reports**
   - Select date range: Current semester
   - View:
     - Total expected: ₹37,20,000 (60 students × ₹62,000)
     - Total collected: ₹28,50,000
     - Pending: ₹8,70,000
   - Identify defaulters
   - Instruct accountant to follow up

2. **Approve Scholarships**
   - Review scholarship applications
   - Verify merit and financial need
   - Approve or reject applications
   - Communicate decision to students

##### Student - Fee Payments

1. **View Fee Details**
   - Navigate to **Profile** → **Fee Details**
   - View assigned fees
   - View payment history
   - Check due dates

2. **Pay Fees Online**
   - Navigate to **Fees** → **Pay Online**
   - Select pending fee
   - Click **Pay Now**
   - Redirect to payment gateway
   - Complete payment
   - Download receipt

[Screenshot: Online payment]

3. **Apply for Scholarship**
   - Navigate to **Profile** → **Scholarships**
   - View available scholarships
   - Click **Apply** for eligible scholarship
   - Upload required documents
   - Submit application
   - Track application status

---

### Stage 8: Graduation & Alumni Management

#### Scenario Example
Rahul has completed his 4-year B.Tech program. He needs to complete final semester formalities, get his degree certificate, and transition to alumni status.

#### Role-Specific Actions

##### Admin Staff - Graduation Processing

1. **Verify Completion Requirements**
   - Navigate to **Students** → Rahul's profile
   - Check:
     - All 8 semesters completed
     - No pending backlogs
     - Attendance ≥ 75% overall
     - All fees cleared
     - No disciplinary actions pending
   - Mark as "Eligible for Graduation"

2. **Generate No Dues Certificate**
   - Navigate to **Students** → Rahul's profile
   - Click **Generate No Dues**
   - System checks:
     - Laboratory: Clear
     - Fees: Clear
   - Generate certificate if all clear
   - If any dues, notify student to clear

[Screenshot: No dues certificate]

3. **Process Degree Certificate**
   - After convocation, navigate to **Students**
   - Find Rahul's record
   - Click **Generate Degree Certificate**
   - Enter degree details:
     - Degree Name: Bachelor of Technology
     - Specialization: Computer Science
     - Division: First Class with Distinction
     - CGPA: 8.7
   - Click **Generate**
   - Print certificate

[Screenshot: Degree certificate]

4. **Update to Alumni Status**
   - Navigate to **Students** → Rahul's profile
   - Change status from "Active" to "Alumni"
   - Archive academic records
   - Move to alumni database
   - Click **Save**

##### HOD - Department Clearance

1. **Department No Dues**
   - Verify all laboratory equipment returned
   - Verify no pending assignments
   - Sign department clearance form

2. **Recommend for Degree**
   - Review complete academic record
   - Verify all requirements met
   - Recommend for degree award
   - Submit to Principal for approval

##### Principal - Final Approval

1. **Approve Graduation List**
   - Navigate to **Reports** → **Student Reports**
   - Generate "Graduation Eligibility Report"
   - Review all eligible students
   - Approve list for convocation
   - Forward to examination board

2. **Convocation Coordination**
   - Plan convocation ceremony
   - Invite chief guest
   - Coordinate degree distribution
   - Manage event logistics

##### HR Manager - Alumni Records

1. **Update Alumni Status**
   - Navigate to **Students** → Rahul's profile
   - Change status from "Active" to "Alumni"
   - Archive academic records
   - Update employment information if provided

##### Student - Graduation Tasks

1. **Clear All Dues**
   - Pay pending fees
   - Obtain no dues from each department

2. **Apply for Degree Certificate**
   - Navigate to **Profile** → **Graduation**
   - Check eligibility status
   - Submit application for degree
   - Upload required documents
   - Pay convocation fee if applicable

[Screenshot: Graduation application]

3. **Update Alumni Information**
   - Contact administration to update employment details
   - Provide professional achievements for records
   - Update contact information

##### Admin Staff - Alumni Relations

1. **Maintain Alumni Database**
   - Navigate to **Students** → filter by status "Alumni"
   - Keep records updated
   - Track career progression
   - Maintain contact information

2. **Organize Alumni Events**
   - Plan alumni meet
   - Send invitations
   - Track RSVPs
   - Manage event registration

3. **Alumni Communication**
   - Navigate to **Notifications**
   - Send updates to alumni
   - Include:
     - Institution updates
     - Alumni achievements
     - Event announcements

---

## 5. Cross-Cutting Role Responsibilities

### Super Admin - System Management

#### Daily Tasks
1. **System Health Monitoring**
   - Check server status
   - Monitor database performance
   - Review error logs
   - Ensure backups completed

2. **User Management**
   - Create new user accounts
   - Assign appropriate roles
   - Deactivate departing employees
   - Reset passwords when requested

3. **Security Management**
   - Review audit logs for suspicious activity
   - Update security patches
   - Manage API keys
   - Configure firewall rules

#### Weekly Tasks
1. **Backup Verification**
   - Verify backup integrity
   - Test restore procedure
   - Update backup retention policy

2. **Performance Optimization**
   - Review system performance metrics
   - Optimize database queries
   - Clear cache if needed

#### Monthly Tasks
1. **System Updates**
   - Apply software updates
   - Update dependencies
   - Test in staging environment
   - Deploy to production

2. **Capacity Planning**
   - Review storage usage
   - Plan for scaling
   - Budget for infrastructure upgrades

### Principal - Institutional Leadership

#### Daily Tasks
1. **Dashboard Review**
   - Review institutional dashboard
   - Check key metrics:
     - Enrollment numbers
     - Attendance rates
     - Fee collection status
     - Upcoming events

2. **Approvals**
   - Review and approve leave requests
   - Approve scholarship applications
   - Approve purchase requests
   - Sign official documents

#### Weekly Tasks
1. **Department Meetings**
   - Meet with HODs
   - Review department performance
   - Address concerns
   - Set action items

2. **Financial Review**
   - Review fee collection reports
   - Approve expenditures
   - Review budget utilization

#### Monthly Tasks
1. **Board Meetings**
   - Prepare performance reports
   - Present to governing board
   - Discuss strategic initiatives
   - Plan for upcoming semester

2. **Stakeholder Communication**
   - Send newsletters to parents
   - Address parent concerns
   - Coordinate with regulatory bodies

### HR Manager - Human Resources

#### Daily Tasks
1. **Attendance Management**
   - Review faculty/staff attendance
   - Address attendance issues
   - Process daily attendance data

2. **Leave Processing**
   - Review leave applications
   - Approve/reject based on policy
   - Update leave balances
   - Notify concerned departments

#### Weekly Tasks
1. **Recruitment Coordination**
   - Review job openings
   - Screen applications
   - Schedule interviews
   - Coordinate with HODs

2. **Employee Relations**
   - Address employee grievances
   - Conduct feedback sessions
   - Plan team-building activities

#### Monthly Tasks
1. **Payroll Processing**
   - Process salary for all employees
   - Adjust for attendance and leaves
   - Calculate deductions
   - Generate payslips

2. **Performance Management**
   - Review performance appraisals
   - Process promotions
   - Plan training programs
   - Update salary structures

---

## 6. Troubleshooting & FAQ

### Common Issues and Solutions

#### Issue 1: Unable to Login
**Problem:** You enter correct credentials but cannot login.

**Solutions:**
- Check your internet connection
- Verify you are using the correct URL
- Clear your browser cache and cookies
- Ensure Caps Lock is off
- Contact administrator to reset your password
- Check if your account has been deactivated

#### Issue 2: Page Not Loading or Slow Performance
**Problem:** Pages take too long to load or display errors.

**Solutions:**
- Refresh the page (F5 or Ctrl+R)
- Check your internet connection speed
- Try a different browser
- Clear browser cache
- Disable browser extensions temporarily
- Contact IT support if issue persists

#### Issue 3: Data Not Saving
**Problem:** After filling a form and clicking Save, data is not saved.

**Solutions:**
- Check all required fields are filled
- Verify data format (dates, numbers, email)
- Check for special characters that might cause errors
- Ensure you have proper permissions
- Try again after refreshing the page
- Contact administrator if issue continues

#### Issue 4: Reports Not Generating
**Problem:** Clicking Generate Report shows no output or error.

**Solutions:**
- Verify selected filters are correct
- Check if data exists for the selected criteria
- Ensure date range is valid
- Try with broader filters
- Clear browser cache
- Check available browser memory

#### Issue 5: Notifications Not Received
**Problem:** You are not receiving expected notifications.

**Solutions:**
- Check notification settings in your profile
- Verify email notifications are enabled
- Check spam/junk folder
- Ensure notification bell is enabled
- Contact administrator to check system settings

### Frequently Asked Questions

**Q1: Can I access Haegl CampusOS from my mobile device?**
A: Yes, Haegl CampusOS is responsive and works on mobile devices. However, for complex operations, we recommend using a desktop or laptop computer.

**Q2: How do I reset my password if I forget it?**
A: Click the "Forgot Password" link on the login page. Enter your registered email address, and you will receive a password reset link. Alternatively, contact your administrator.

**Q3: Can I export data to Excel for further analysis?**
A: Yes, most reports and data tables support export to Excel, CSV, and PDF formats. Use the Export button on any page to download data.

**Q4: What should I do if I encounter a system error?**
A: Note the error message, what you were doing when it occurred, and contact your system administrator. Include a screenshot if possible.

**Q5: Is my data secure in Haegl CampusOS?**
A: Yes, Haegl CampusOS uses industry-standard security measures including encryption, secure authentication, and regular backups. However, always follow security best practices like using strong passwords.

**Q6: Can multiple users work on the same data simultaneously?**
A: Yes, the system supports concurrent users. However, avoid editing the same record simultaneously to prevent conflicts.

**Q7: How often should I back up my data?**
A: For self-hosted deployments, we recommend daily automated backups. For cloud-hosted versions, backups are managed automatically.

**Q8: Can I customize the fields in forms?**
A: Some fields can be customized by administrators. Contact your system administrator for specific customization requests.

**Q9: What browser should I use for the best experience?**
A: We recommend Google Chrome for the best experience. Mozilla Firefox and Microsoft Edge are also fully supported.

**Q10: How do I request new features or report bugs?**
A: Contact your institution's system administrator or use the support contact information provided in Section 8.

---

## 7. Glossary

- **Academic Year**: The annual period during which students attend classes (e.g., 2024-2025)
- **API**: Application Programming Interface - allows different software systems to communicate
- **Assignment**: Academic task given to students to complete outside class
- **Attendance**: Record of a student's presence in class
- **Batch**: A group of students admitted in the same academic year
- **CSV**: Comma-Separated Values - a file format for storing tabular data
- **Dashboard**: The main overview screen showing key statistics and activities
- **Defaulters**: Students with attendance below the required minimum
- **Department**: Academic division within the institution (e.g., Computer Science, Mathematics)
- **Designation**: Job title or position (e.g., Professor, Lecturer, Accountant)
- **ERP**: Enterprise Resource Planning - integrated management system
- **Faculty**: Teaching staff members
- **Fee Structure**: Defined categories and amounts of fees to be collected
- **Grade Card**: Official document showing a student's exam performance
- **HOD**: Head of Department - faculty member leading a department
- **Hall Ticket**: Admission card for examinations
- **JWT**: JSON Web Token - used for secure authentication
- **Leave Type**: Category of leave (Sick Leave, Casual Leave, Earned Leave)
- **Payroll**: Process of paying employees
- **Program**: Course of study (e.g., B.Tech, B.Com, M.Sc)
- **Promotion**: Moving a student to the next semester/year based on performance
- **Role**: Set of permissions assigned to a user (e.g., Admin, Faculty, Student)
- **Section**: Subdivision of a class for practical purposes
- **Semester**: Half of an academic year (typically 6 months)
- **Subject**: Specific course within a program
- **Timetable**: Schedule showing when and where classes are held
- **Time Slot**: Specific period during which a class is scheduled

---

## 8. Support & Contact

### Getting Help

If you need assistance with Haegl CampusOS, there are several ways to get help:

#### Within the Application
- **Help Documentation**: Access integrated help guides from the Help menu
- **Chat Support**: Click the chat icon for instant support (if enabled)
- **Submit Ticket**: Use the support ticket system to report issues

#### Contact Information
- **Email Support**: admin@collegeerp.com
- **Phone Support**: [Your Institution's Support Phone Number]
- **Office Hours**: [Your Institution's Support Hours]

#### Training Resources
- **Video Tutorials**: Access our library of video guides
- **Webinars**: Register for live training sessions
- **User Guides**: Download detailed PDF guides for each module

#### Community
- **User Forum**: Connect with other users and share best practices
- **Knowledge Base**: Search our extensive knowledge base articles
- **Feedback**: Submit feature requests and improvement suggestions

### Emergency Contacts
For critical system outages or security concerns:
- **Emergency Hotline**: [Emergency Contact Number]
- **Security Team**: security@collegeerp.com

### System Status
Check current system status and maintenance schedules at:
- **Status Page**: [Your Status Page URL]
- **Twitter**: [@YourSystemStatus]

---

## Appendix

### A. Keyboard Shortcuts
- **Ctrl + S**: Save (in forms)
- **Ctrl + F**: Search (in tables)
- **Ctrl + P**: Print current page
- **Esc**: Close modal or cancel action
- **Enter**: Submit form

### B. File Upload Guidelines
- **Supported Formats**: PDF, JPG, PNG, DOC, DOCX
- **Maximum File Size**: 5MB per file
- **Recommended Resolution**: 300 DPI for documents

### C. Browser Compatibility
- **Chrome**: Fully supported (recommended)
- **Firefox**: Fully supported
- **Edge**: Fully supported
- **Safari**: Supported (version 14+)
- **Internet Explorer**: Not supported

---

**Document Version:** 2.0  
**Last Updated:** August 2026  
**Software Version:** Haegl CampusOS v1.0

---

*This manual is confidential and intended for authorized users of Haegl CampusOS only. Do not distribute without permission.*
