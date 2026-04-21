# System Workflow Documentation
## AI-Powered Citizen Assistance and E-Government System
### Municipality of Nagcarlan, Laguna

---

## 📋 Table of Contents
1. [System Overview](#system-overview)
2. [User Types & Roles](#user-types--roles)
3. [Authentication Workflow](#authentication-workflow)
4. [Citizen Workflows](#citizen-workflows)
5. [Admin Workflows](#admin-workflows)
6. [Chatbot System Workflow](#chatbot-system-workflow)
7. [Notification System](#notification-system)
8. [Service Request Workflows](#service-request-workflows)
9. [Complaint Management Workflow](#complaint-management-workflow)
10. [System Architecture](#system-architecture)

---

## System Overview

The system is a comprehensive e-government platform built with Flask that provides:
- **AI-Powered Chatbot** for citizen assistance
- **Citizen Registration & Management**
- **Complaint Submission & Tracking**
- **Municipal Service Requests** (Facility & Vehicle)
- **Admin Dashboards** with role-based access
- **Notification System** for real-time updates
- **FAQ & Announcement Management**

---

## User Types & Roles

### 1. **Citizens**
- Register and create accounts
- Submit complaints
- Request municipal services (facilities, vehicles)
- Interact with AI chatbot
- View announcements and FAQs
- Track their requests and complaints

### 2. **System Administrators** (`system_admin`)
- Full system access
- User management
- System configuration
- Database management
- System-wide reports

### 3. **Municipal Administrators** (`municipal_admin`)
- Manage citizen complaints
- Approve/reject facility requests
- Approve/reject vehicle requests
- Assign staff to requests
- View municipal statistics

### 4. **Secretary** (`secretary`)
- Manage citizen registrations
- Verify citizen accounts
- Handle document requests
- Administrative support tasks

### 5. **MHO Staff** (`mho_staff`)
- Manage vehicle requests (ambulance, service vehicles)
- Schedule medical personnel
- Track ambulance fleet
- Update request statuses
- Medical service coordination

---

## Authentication Workflow

### Unified Login System

```
┌─────────────────────────────────────────────────────────────┐
│                    USER ACCESSES SYSTEM                     │
│                  (http://localhost:5000)                     │
└───────────────────────┬───────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│              /auth/login (Unified Login Page)               │
└───────────────────────┬───────────────────────────────────┘
                        │
                        ▼
            ┌───────────────────────┐
            │  User Enters Credentials │
            │  (Email or Username)    │
            └───────────┬─────────────┘
                        │
        ┌───────────────┴───────────────┐
        │                               │
        ▼                               ▼
┌───────────────┐              ┌───────────────┐
│ Email Format  │              │ Username      │
│ (@ present)   │              │ Format        │
└───────┬───────┘              └───────┬───────┘
        │                               │
        ▼                               ▼
┌──────────────────┐          ┌──────────────────┐
│ Citizen Login    │          │ Admin Login      │
│ (Citizen Model)  │          │ (User Model)     │
└────────┬─────────┘          └────────┬─────────┘
         │                               │
         │                               │
         └───────────┬───────────────────┘
                     │
                     ▼
         ┌───────────────────────┐
         │  Validate Credentials │
         │  Check Password Hash  │
         └───────────┬───────────┘
                     │
         ┌───────────┴───────────┐
         │                       │
         ▼                       ▼
    ┌────────┐            ┌──────────┐
    │ Valid  │            │ Invalid  │
    └───┬────┘            └────┬─────┘
        │                      │
        │                      ▼
        │              ┌──────────────┐
        │              │ Show Error   │
        │              │ Return to    │
        │              │ Login Page   │
        │              └──────────────┘
        │
        ▼
┌───────────────────────┐
│ Check Account Status  │
│ (is_active, verified) │
└───────────┬───────────┘
            │
    ┌───────┴────────┐
    │               │
    ▼               ▼
┌────────┐    ┌──────────┐
│ Active │    │ Inactive │
└───┬────┘    └────┬─────┘
    │              │
    │              ▼
    │         ┌──────────────┐
    │         │ Show Warning │
    │         │ Account      │
    │         │ Deactivated  │
    │         └──────────────┘
    │
    ▼
┌───────────────────────┐
│ Create User Session   │
│ (Flask-Login)         │
│ Update last_login     │
└───────────┬───────────┘
            │
            ▼
┌─────────────────────────────────────────┐
│      Route Based on User Type           │
│                                         │
│  Citizen → /chatbot/chat_page          │
│  Admin → Role-based Dashboard:          │
│    - system_admin → /system-admin/     │
│    - municipal_admin → /municipal-admin/│
│    - secretary → /secretary/           │
│    - mho_staff → /mho-staff/           │
│    - admin → /admin/dashboard          │
└─────────────────────────────────────────┘
```

### Password Reset Workflow

```
1. User clicks "Forgot Password"
2. Enters email/username
3. System generates reset token (32-char random string)
4. Token stored with expiration (1 hour)
5. Email sent with reset link
6. User clicks link → /auth/reset-password/<token>
7. System validates token & expiration
8. User enters new password
9. Password hashed and stored
10. Token cleared
11. User redirected to login
```

---

## Citizen Workflows

### 1. Registration Workflow

```
┌─────────────────────────────────────────────────────────────┐
│              Citizen Registration Process                   │
└─────────────────────────────────────────────────────────────┘

Step 1: Access Registration Page
  → /public/register or /citizen/register
  
Step 2: Fill Registration Form
  ├─ Personal Information
  │  ├─ First Name, Middle Name, Last Name
  │  ├─ Birth Date, Gender, Civil Status
  │  └─ Nationality
  │
  ├─ Address Information
  │  ├─ House Number, Street
  │  ├─ Barangay
  │  ├─ Municipality (default: Nagcarlan)
  │  ├─ Province (default: Laguna)
  │  └─ Postal Code
  │
  ├─ Contact Information
  │  ├─ Email (unique)
  │  ├─ Phone Number
  │  └─ Emergency Contact Details
  │
  ├─ Employment Information
  │  ├─ Occupation
  │  ├─ Employer
  │  └─ Monthly Income
  │
  ├─ Identity Verification
  │  ├─ Valid ID Type (Driver's License, Passport, etc.)
  │  ├─ Valid ID Number (unique, primary identifier)
  │  ├─ Upload Valid ID (photo)
  │  └─ Upload Profile Photo
  │
  └─ Account Security
     ├─ Password
     └─ Confirm Password

Step 3: Email Verification
  ├─ System generates 6-digit confirmation code
  ├─ Code sent to email (via Zoho Mail)
  ├─ Code expires in 15 minutes
  └─ User enters code to verify email

Step 4: Account Creation
  ├─ Password hashed (Werkzeug)
  ├─ Citizen record created
  ├─ Email verification status: pending
  └─ Account status: active, not verified

Step 5: Admin Verification (Optional)
  ├─ Secretary reviews registration
  ├─ Verifies ID documents
  ├─ Marks account as verified
  └─ Citizen receives notification

Step 6: Login Access
  └─ Citizen can now login and access services
```

### 2. Complaint Submission Workflow

```
┌─────────────────────────────────────────────────────────────┐
│              Complaint Submission Process                   │
└─────────────────────────────────────────────────────────────┘

1. Citizen logs in
   ↓
2. Navigate to "Submit Complaint" (/citizen/complaint)
   ↓
3. Fill Complaint Form:
   ├─ Complaint Type (traffic, flooding, noise, etc.)
   ├─ Title (10-200 characters)
   ├─ Description (20-2000 characters)
   ├─ Location (exact address)
   ├─ Severity Level (low, medium, high, critical)
   ├─ Contact Preference (email, phone, sms, any)
   ├─ Urgency Reason (optional)
   ├─ Upload Evidence Photo (optional)
   └─ Submit
   ↓
4. System Processing:
   ├─ Calculate Priority Score:
   │  ├─ Base: severity level (1-4 points)
   │  └─ Bonus: +1 if urgency reason provided
   ├─ Save photo (if uploaded) to complaint_photos/
   ├─ Create Complaint record:
   │  ├─ Status: 'submitted'
   │  ├─ Priority Score: calculated
   │  └─ Submitted Date: current timestamp
   └─ Commit to database
   ↓
5. Notification System:
   ├─ Citizen Notification:
   │  └─ "Your [type] complaint has been submitted"
   │
   └─ Admin Notifications (all active admins):
      ├─ Title: "🚨 [PRIORITY] - [Complaint Type]"
      ├─ Message: "New complaint from [Citizen Name]"
      ├─ Priority: 'high' if score ≥ 3, else 'normal'
      └─ Related ID: complaint.id
   ↓
6. Admin Review Process (see Admin Workflows)
   ↓
7. Status Updates:
   ├─ submitted → under_investigation
   ├─ under_investigation → resolved
   └─ resolved → closed
   ↓
8. Citizen receives notifications at each status change
```

### 3. Facility Request Workflow

```
┌─────────────────────────────────────────────────────────────┐
│              Facility Request Process                       │
└─────────────────────────────────────────────────────────────┘

1. Citizen Login
   ↓
2. Navigate to "Request Facility" (/citizen/facility-request)
   ↓
3. Fill Request Form:
   ├─ Facility Type (covered_court, recs_village, etc.)
   ├─ Purpose (required)
   ├─ Requested Date & Time
   ├─ Duration (hours)
   ├─ Upload Request Letter (required)
   └─ Submit
   ↓
4. System Creates Request:
   ├─ Status: 'pending'
   ├─ Auto-fill: requester_name, contact_number from profile
   └─ Save request letter file
   ↓
5. Notification:
   └─ Municipal Admin receives notification
   ↓
6. Admin Review (Municipal Admin):
   ├─ View request details
   ├─ Check facility availability
   ├─ Review request letter
   └─ Decision: Approve / Reject
   ↓
7a. If Approved:
    ├─ Status: 'approved'
    ├─ Set fees (based on ordinance)
    ├─ Assign to admin user
    ├─ Approved date: current timestamp
    ├─ Notify Citizen: "Your facility request approved"
    └─ Notify MHO Staff (if applicable)
    ↓
7b. If Rejected:
    ├─ Status: 'rejected'
    ├─ Set rejection_reason
    └─ Notify Citizen: "Your facility request rejected"
    ↓
8. Facility Usage:
   ├─ Status: 'completed' (after use)
   └─ Citizen can provide feedback
```

### 4. Vehicle Request Workflow

```
┌─────────────────────────────────────────────────────────────┐
│              Vehicle Request Process                        │
└─────────────────────────────────────────────────────────────┘

1. Citizen Login
   ↓
2. Navigate to "Request Vehicle" (/citizen/vehicle-request)
   ↓
3. Select Vehicle Type:
   ├─ Ambulance
   │  ├─ Patient Name (required)
   │  ├─ Illness Description (required)
   │  ├─ Destination (required)
   │  └─ Upload Certificate of Indigency
   │
   └─ Service Vehicle
      ├─ Purpose (required)
      └─ Destination (required)
   ↓
4. Fill Additional Details:
   ├─ Requested Date & Time
   ├─ Upload Request Letter (required)
   └─ Submit
   ↓
5. System Creates Request:
   ├─ Status: 'pending'
   └─ Auto-fill: requester_name, contact_number
   ↓
6. Notification:
   └─ Municipal Admin receives notification
   ↓
7. Admin Review (Municipal Admin):
   ├─ View request details
   ├─ Review documents
   └─ Decision: Approve / Reject
   ↓
8a. If Approved:
    ├─ Status: 'approved'
    ├─ Assign to Municipal Admin
    ├─ Notify Citizen: "Vehicle request approved"
    └─ Notify MHO Staff: "New approved vehicle request"
    ↓
8b. If Rejected:
    ├─ Status: 'rejected'
    ├─ Set rejection_reason
    └─ Notify Citizen
    ↓
9. MHO Staff Processing:
   ├─ View approved requests
   ├─ Assign ambulance/vehicle
   ├─ Assign driver & nurse (for ambulance)
   ├─ Schedule service
   ├─ Update status: 'in_transit'
   └─ Track completion
   ↓
10. Status Flow:
    pending → approved → in_transit → completed
```

---

## Admin Workflows

### 1. Complaint Management Workflow

```
┌─────────────────────────────────────────────────────────────┐
│           Admin Complaint Management Process                 │
└─────────────────────────────────────────────────────────────┘

1. Admin Login (Municipal Admin or System Admin)
   ↓
2. Access Complaint Dashboard (/admin/complaints)
   ↓
3. View Complaints:
   ├─ Filter by status, type, severity
   ├─ Sort by priority score, date
   └─ Search by citizen name, location
   ↓
4. Review Complaint:
   ├─ View complaint details
   ├─ View uploaded photo (if any)
   ├─ View citizen information
   ├─ Check priority score
   └─ View complaint history
   ↓
5. Assign Complaint (Optional):
   ├─ Assign to specific admin user
   └─ Add assignment notes
   ↓
6. Update Status:
   ├─ submitted → under_investigation
   │  └─ Notify citizen: "Complaint under investigation"
   │
   ├─ under_investigation → resolved
   │  ├─ Add resolution_notes
   │  ├─ Set resolved_date
   │  └─ Notify citizen: "Complaint resolved"
   │
   └─ resolved → closed
      └─ Notify citizen: "Complaint closed"
   ↓
7. Generate Reports:
   ├─ Complaints by type
   ├─ Resolution time statistics
   ├─ Priority distribution
   └─ Citizen satisfaction metrics
```

### 2. Citizen Verification Workflow (Secretary)

```
┌─────────────────────────────────────────────────────────────┐
│         Citizen Account Verification Process                │
└─────────────────────────────────────────────────────────────┘

1. Secretary Login
   ↓
2. Access Citizen Management (/admin/citizens or /secretary/citizens)
   ↓
3. View Pending Verifications:
   ├─ List of unverified citizens
   ├─ Registration date
   └─ Verification status
   ↓
4. Review Citizen Profile:
   ├─ Personal information
   ├─ Address details
   ├─ Valid ID (view uploaded file)
   ├─ Profile photo
   └─ Registration date
   ↓
5. Verification Decision:
   ├─ Approve Verification:
   │  ├─ Set is_verified = True
   │  ├─ Set verification_date = now
   │  ├─ Set verified_by = secretary.id
   │  └─ Notify citizen: "Account verified"
   │
   └─ Reject/Request More Info:
      ├─ Archive account (optional)
      └─ Notify citizen: "Verification pending"
   ↓
6. Verified citizens can access all services
```

### 3. Service Request Management (Municipal Admin)

```
┌─────────────────────────────────────────────────────────────┐
│         Service Request Management Process                  │
└─────────────────────────────────────────────────────────────┘

Facility Requests:
1. View pending facility requests
2. Review request details & letter
3. Check facility availability
4. Approve/Reject with notes
5. Set fees (if approved)
6. Notify citizen & MHO staff

Vehicle Requests:
1. View pending vehicle requests
2. Review request details & documents
3. Verify indigency certificate (for ambulance)
4. Approve/Reject with notes
5. Assign driver/nurse (if approved)
6. Notify citizen & MHO staff
7. Track request status
```

### 4. MHO Staff Workflow

```
┌─────────────────────────────────────────────────────────────┐
│              MHO Staff Service Management                   │
└─────────────────────────────────────────────────────────────┘

1. MHO Staff Login
   ↓
2. Access MHO Dashboard (/mho-staff/dashboard)
   ↓
3. View Approved Requests:
   ├─ Vehicle requests (ambulance, service vehicles)
   └─ Facility requests (if applicable)
   ↓
4. Vehicle Request Processing:
   ├─ View request details
   ├─ Check ambulance availability
   ├─ Assign ambulance from fleet
   ├─ Assign driver & nurse (for ambulance)
   ├─ Schedule pickup time
   ├─ Update status: 'in_transit'
   └─ Track completion
   ↓
5. Ambulance Fleet Management:
   ├─ View ambulance status
   ├─ Check maintenance schedule
   ├─ Assign personnel
   └─ Update location
   ↓
6. Medical Personnel Management:
   ├─ View staff schedules
   ├─ Assign shifts
   └─ Track availability
   ↓
7. Update Request Status:
   ├─ in_transit → completed
   ├─ Add completion notes
   └─ Notify citizen
```

---

## Chatbot System Workflow

```
┌─────────────────────────────────────────────────────────────┐
│              AI Chatbot Interaction Flow                     │
└─────────────────────────────────────────────────────────────┘

1. User Access:
   ├─ Public: /chatbot/chat_page (no login required)
   └─ Citizen: /chatbot/chat_page (logged in)
   ↓
2. Chat Interface Loads:
   ├─ Initialize conversation history (empty)
   ├─ Display welcome message
   └─ Show FAQ suggestions (optional)
   ↓
3. User Sends Message:
   ├─ User types message in input field
   ├─ Message displayed in chat UI
   └─ Show typing indicator
   ↓
4. Frontend Processing:
   ├─ Build conversation history (last 10 turns)
   ├─ Prepare API request:
   │  ├─ Endpoint: /chatbot/api/chat/nlu
   │  ├─ Method: POST
   │  ├─ Body: {
   │  │     message: user_message,
   │  │     conversation_history: [...]
   │  │   }
   │  └─ Headers: Content-Type: application/json
   └─ Send request to backend
   ↓
5. Backend Processing (/chatbot/api/chat/nlu):
   ├─ Validate request (JSON, message present)
   ├─ Get OpenRouter service instance
   ├─ Build messages array:
   │  ├─ System prompt (municipal assistant context)
   │  ├─ Conversation history (if any)
   │  └─ Current user message
   ├─ Call OpenRouter API:
   │  ├─ Model: deepseek/deepseek-chat
   │  ├─ API Key: from config
   │  └─ Generate response
   └─ Return JSON response:
      ├─ response: generated text
      ├─ status: 'success' or 'error'
      ├─ source: 'openrouter' or 'error'
      └─ confidence: score (if available)
   ↓
6. Frontend Receives Response:
   ├─ Hide typing indicator
   ├─ Display bot response in chat UI
   ├─ Update conversation history:
   │  ├─ Add user message
   │  └─ Add bot response
   └─ Keep only last 10 turns (token limit)
   ↓
7. Error Handling:
   ├─ API Error:
   │  ├─ Display error message
   │  └─ Don't add to conversation history
   │
   └─ Network Error:
      ├─ Show retry option
      └─ Log error
   ↓
8. Optional: Save Chat Session (if logged in):
   ├─ Create ChatSession record
   ├─ Save ChatMessage records
   └─ Link to user/citizen
```

### Chatbot System Prompt Context

The chatbot is configured with a system prompt that includes:
- Municipal information (Nagcarlan, Laguna)
- Available services and departments
- FAQ knowledge base
- Response guidelines (helpful, accurate, professional)

---

## Notification System

### Notification Types

1. **System Notifications**: General system updates
2. **Complaint Notifications**: Complaint status changes
3. **Service Request Notifications**: Request approvals/rejections
4. **Facility Request Notifications**: Facility booking updates
5. **Vehicle Request Notifications**: Vehicle service updates

### Notification Flow

```
┌─────────────────────────────────────────────────────────────┐
│              Notification Creation & Delivery                │
└─────────────────────────────────────────────────────────────┘

1. Event Triggers Notification:
   ├─ Complaint submitted/updated
   ├─ Service request approved/rejected
   ├─ Account verified
   └─ System announcement
   ↓
2. NotificationManager.create_notification():
   ├─ Determine recipient (user_id or citizen_id)
   ├─ Set notification type & priority
   ├─ Create Notification record:
   │  ├─ title, message
   │  ├─ notification_type
   │  ├─ priority (low, normal, high, urgent)
   │  ├─ related_id (complaint_id, request_id, etc.)
   │  ├─ is_read: False
   │  └─ created_at: now
   └─ Save to database
   ↓
3. Notification Display:
   ├─ Real-time count badge (AJAX polling)
   ├─ Notification dropdown menu
   └─ Notification center page
   ↓
4. User Interaction:
   ├─ View notification → Mark as read
   ├─ Click notification → Navigate to related item
   └─ Mark all as read
   ↓
5. API Endpoints:
   ├─ GET /api/notifications/count
   │  └─ Returns unread count
   │
   ├─ GET /api/notifications/recent
   │  └─ Returns recent unread notifications (limit 5)
   │
   └─ POST /api/notifications/mark-read/<id>
      └─ Marks notification as read
```

### Notification Priority Levels

- **Low**: Informational updates
- **Normal**: Standard status changes
- **High**: Important updates requiring attention
- **Urgent**: Critical updates requiring immediate action

---

## Service Request Workflows

### Facility Request Lifecycle

```
pending → approved → completed
         ↓
      rejected
```

**States:**
- **pending**: Awaiting admin review
- **approved**: Admin approved, ready for use
- **rejected**: Admin rejected (with reason)
- **completed**: Facility used, service completed

### Vehicle Request Lifecycle

```
pending → approved → in_transit → completed
         ↓
      rejected
```

**States:**
- **pending**: Awaiting admin review
- **approved**: Admin approved, awaiting MHO scheduling
- **in_transit**: Vehicle dispatched, service in progress
- **completed**: Service completed
- **rejected**: Admin rejected (with reason)

---

## Complaint Management Workflow

### Complaint Lifecycle

```
submitted → under_investigation → resolved → closed
```

**States:**
- **submitted**: Citizen submitted, awaiting review
- **under_investigation**: Admin assigned, investigation ongoing
- **resolved**: Issue resolved, resolution notes added
- **closed**: Complaint closed, no further action

### Priority Scoring System

```
Priority Score = Base Score + Urgency Bonus

Base Score (Severity):
- Low: 1 point
- Medium: 2 points
- High: 3 points
- Critical: 4 points

Urgency Bonus:
- +1 point if urgency_reason provided

Total Priority Score:
- 1-2: Normal Priority
- 3-4: High Priority
- 5: Critical Priority
```

---

## System Architecture

### Application Structure

```
DW08_CAPSTONE/
├── app.py                    # Main application entry point
├── config.py                 # Configuration settings
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── models.py            # Database models (SQLAlchemy)
│   ├── forms.py             # WTForms definitions
│   │
│   ├── auth/                # Authentication blueprint
│   │   └── routes.py        # Login, logout, password reset
│   │
│   ├── citizen/             # Citizen blueprint
│   │   └── routes.py        # Citizen services, profile
│   │
│   ├── admin/               # Admin blueprint
│   │   ├── routes.py       # Admin dashboard, management
│   │   └── dashboards/     # Role-specific dashboards
│   │       ├── system_admin/
│   │       ├── municipal_admin/
│   │       ├── secretary/
│   │       └── mho_staff/
│   │
│   ├── public/              # Public blueprint
│   │   └── routes.py       # Homepage, announcements
│   │
│   ├── chatbot/             # Chatbot blueprint
│   │   └── routes.py       # Chat interface, API endpoints
│   │
│   ├── utils/               # Utility modules
│   │   ├── notifications.py # NotificationManager
│   │   ├── email.py         # Email utilities
│   │   ├── openrouter_service.py # AI service integration
│   │   └── photo.py         # File upload handling
│   │
│   ├── templates/           # Jinja2 templates
│   └── static/              # CSS, JS, images
│
└── instance/
    └── app.db              # SQLite database (legacy)
    └── mrms.db             # Medical Records DB (if used)
```

### Database Models

**Core Models:**
- `User`: Admin users (system_admin, municipal_admin, secretary, mho_staff)
- `Citizen`: Citizen users
- `FAQ`: Frequently asked questions
- `Announcement`: System announcements
- `Notification`: User notifications

**Service Models:**
- `Complaint`: Citizen complaints
- `MunicipalService`: Available municipal services
- `FacilityRequest`: Facility booking requests
- `VehicleRequest`: Vehicle service requests
- `Facility`: Municipal facilities

**Medical Service Models:**
- `Ambulance`: Ambulance fleet
- `MedicalPersonnel`: Medical staff (drivers, nurses)
- `MedicalActivity`: Service activity tracking
- `PersonnelSchedule`: Staff scheduling

**System Models:**
- `ChatSession`: Chatbot conversation sessions
- `ChatMessage`: Individual chat messages
- `Log`: System logging
- `AuditLog`: Audit trail
- `SystemConfig`: System configuration
- `CSMFeedback`: Citizen service feedback

### Technology Stack

**Backend:**
- Flask (Python web framework)
- SQLAlchemy (ORM)
- Flask-Login (authentication)
- Flask-Mail (email)
- Flask-Migrate (database migrations)
- PyMySQL (MySQL connector)

**Frontend:**
- Bootstrap 5 (UI framework)
- JavaScript (AJAX, DOM manipulation)
- HTML5/CSS3

**AI/ML:**
- OpenRouter API (DeepSeek model)
- Natural Language Processing

**Database:**
- MySQL (via XAMPP)

### API Endpoints

**Authentication:**
- `GET/POST /auth/login` - Unified login
- `GET /auth/logout` - Logout
- `GET/POST /auth/forgot-password` - Password reset request
- `GET/POST /auth/reset-password/<token>` - Password reset

**Citizen Services:**
- `GET/POST /citizen/complaint` - Submit complaint
- `GET /citizen/my-complaints` - View complaints
- `GET/POST /citizen/facility-request` - Request facility
- `GET/POST /citizen/vehicle-request` - Request vehicle
- `GET /citizen/my-requests` - View requests

**Admin:**
- `GET /admin/dashboard` - Admin dashboard
- `GET /admin/complaints` - Manage complaints
- `GET /admin/facility-requests` - Manage facility requests
- `GET /admin/vehicle-requests` - Manage vehicle requests
- `GET /admin/citizens` - Manage citizens

**Chatbot:**
- `GET /chatbot/chat_page` - Chat interface
- `POST /chatbot/api/chat/nlu` - Chat API endpoint
- `GET /chatbot/api/chat/status` - Service status

**Notifications:**
- `GET /api/notifications/count` - Unread count
- `GET /api/notifications/recent` - Recent notifications
- `POST /api/notifications/mark-read/<id>` - Mark as read

**Public:**
- `GET /` - Homepage
- `GET /announcements` - Public announcements
- `GET /about` - About page
- `GET /citizen-charter` - Citizen charter

---

## Data Flow Diagrams

### Complaint Submission Data Flow

```
Citizen Browser
    │
    ├─→ Submit Complaint Form
    │       │
    │       ├─→ Validate Form Data
    │       ├─→ Upload Photo (if any)
    │       ├─→ Calculate Priority Score
    │       └─→ Create Complaint Record
    │               │
    │               ├─→ Database (MySQL)
    │               │   └─→ Complaint Table
    │               │
    │               └─→ NotificationManager
    │                       │
    │                       ├─→ Create Citizen Notification
    │                       │   └─→ Notification Table
    │                       │
    │                       └─→ Create Admin Notifications
    │                           └─→ Notification Table (all admins)
    │
    └─→ Response: Success Message
            │
            └─→ Redirect to Complaint Page
```

### Chatbot Request Data Flow

```
User Browser
    │
    ├─→ Send Message (JavaScript)
    │       │
    │       └─→ POST /chatbot/api/chat/nlu
    │               │
    │               ├─→ Flask Route Handler
    │               │       │
    │               │       ├─→ Validate Request
    │               │       ├─→ Get OpenRouter Service
    │               │       └─→ Build Messages Array
    │               │               │
    │               │               └─→ OpenRouter API Call
    │               │                       │
    │               │                       ├─→ DeepSeek Model
    │               │                       │   └─→ Generate Response
    │               │                       │
    │               │                       └─→ Return Response
    │               │
    │               └─→ JSON Response
    │                       │
    │                       └─→ Display in Chat UI
    │
    └─→ Update Conversation History
```

---

## Security Features

1. **Password Security:**
   - Passwords hashed using Werkzeug (PBKDF2)
   - Never stored in plain text

2. **Session Management:**
   - Flask-Login session handling
   - Secure session cookies
   - Session timeout

3. **CSRF Protection:**
   - Flask-WTF CSRF tokens
   - Form validation

4. **Input Validation:**
   - WTForms validation
   - SQL injection prevention (SQLAlchemy ORM)
   - File upload validation

5. **Access Control:**
   - Role-based access control (RBAC)
   - Route decorators (@login_required, @admin_required)
   - User type checking

6. **File Upload Security:**
   - File type validation
   - Secure file storage
   - Filename sanitization

---

## Error Handling

1. **Database Errors:**
   - Transaction rollback
   - Error logging
   - User-friendly error messages

2. **API Errors:**
   - Try-catch blocks
   - Error response formatting
   - Fallback mechanisms

3. **File Upload Errors:**
   - File size limits
   - Type validation
   - Storage error handling

4. **Authentication Errors:**
   - Invalid credentials
   - Account deactivated
   - Email verification required

---

## System Maintenance

### Logging
- System logs stored in `Log` model
- Audit trail in `AuditLog` model
- Error logging to console/files

### Database Maintenance
- Regular backups recommended
- Migration support via Flask-Migrate
- Index optimization

### Performance Optimization
- Database query optimization
- Caching (if implemented)
- Static file serving
- API rate limiting (if needed)

---

## Future Enhancements

Potential improvements:
1. Real-time notifications (WebSocket)
2. Mobile app integration
3. SMS notifications
4. Advanced analytics dashboard
5. Document management system
6. Payment integration
7. Multi-language support
8. Advanced chatbot features
9. Integration with external services
10. Automated report generation

---

**Document Version:** 1.0  
**Last Updated:** 2024  
**System:** AI-Powered Citizen Assistance and E-Government System  
**Municipality:** Nagcarlan, Laguna, Philippines
