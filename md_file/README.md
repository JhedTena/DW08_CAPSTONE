# AI-Powered Citizen Assistance and E-Government Chatbot for the Municipality of Nagcarlan, Laguna

A comprehensive e-government system built with Flask using a modular blueprint architecture, featuring an AI-powered chatbot, user management, and administrative tools for the Municipality of Nagcarlan, Laguna.

## 🚀 Features

- **Secure Authentication System**
  - User login/logout with session management
  - Password reset functionality via email
  - Role-based access control
  - Secure password hashing

- **Admin Dashboard**
  - User management
  - FAQ management
  - Announcement system
  - System statistics and reports

- **AI-Powered Chatbot**
  - Citizen assistance interface
  - Natural language processing
  - FAQ integration
  - Chat history tracking

- **Public Portal**
  - Citizen-facing interface
  - Announcement display
  - About page
  - Responsive design

## 🏗️ **Blueprint Architecture**

The project follows Flask blueprint best practices for better organization and maintainability:

### **Blueprint Structure**
```
app/
├── __init__.py          # App factory + extensions
├── models.py            # Database models
├── forms.py             # Form definitions
│
├── auth/                # Authentication blueprint
│   ├── __init__.py
│   ├── routes.py        # Login, logout, password reset
│   └── templates/       # Auth templates
│
├── users/               # User management blueprint
│   ├── __init__.py
│   ├── routes.py        # Profile, change password
│   └── templates/       # User templates
│
├── admin/               # Admin functionality blueprint
│   ├── __init__.py
│   ├── routes.py        # Dashboard, user management
│   └── templates/       # Admin templates
│
├── public/              # Public-facing blueprint
│   ├── __init__.py
│   ├── routes.py        # Homepage, announcements
│   └── templates/       # Public templates
│
├── chatbot/             # Chatbot functionality blueprint
│   ├── __init__.py
│   ├── routes.py        # Chat interface
│   └── templates/       # Chatbot templates
│
├── utils/               # Utility functions
│   ├── __init__.py
│   └── email.py         # Email utilities
│
├── static/              # Static assets
│   ├── css/
│   ├── js/
│   └── images/
│
└── templates/           # Base templates
    └── layout.html      # Main layout template
```

## 🛠️ Technology Stack

- **Backend**: Flask (Python) with Blueprint architecture
- **Database**: MySQL (XAMPP)
- **Frontend**: Bootstrap 5, HTML5, CSS3, JavaScript
- **Authentication**: Flask-Login, Flask-WTF
- **Database ORM**: SQLAlchemy
- **Email**: Flask-Mail (for password reset)

## 📋 Prerequisites

Before running this application, ensure you have:

1. **Python 3.8+** installed
2. **XAMPP** installed and running (for MySQL database)
3. **Git** (for cloning the repository)

## 🚀 Installation & Setup

### **1. Clone the Repository**
```bash
git clone <repository-url>
cd DW08_CAPSTONE
```

### **2. Create Virtual Environment**
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

### **3. Install Dependencies**
```bash
pip install -r requirements.txt
```

### **4. Start XAMPP**
1. Open XAMPP Control Panel
2. Start Apache and MySQL services
3. Ensure MySQL is running on port 3306

### **5. Setup MySQL Database**
```bash
python setup_mysql_db.py
```

This script will:
- Create the database `dw08_capstone_db` in your XAMPP MySQL server
- Create all necessary tables
- Create an initial admin user

**Alternative Method (via phpMyAdmin):**
1. Open phpMyAdmin at `http://localhost/phpmyadmin`
2. Click "Import" and select `DW08_CAPSTONE_DB.sql`
3. Click "Go" to import the database

### **6. Configure Environment Variables (Optional)**
Create a `.env` file in the root directory:
```env
SECRET_KEY=your-secret-key-here
DATABASE_URL=mysql+pymysql://root:@localhost/dw08_capstone_db
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-password
BASE_URL=http://localhost:5000
```

### **7. Run the Application**
```bash
python app.py
```

The application will be available at: `http://localhost:5000`

## 🔐 Default Login Credentials

- **Username**: `admin`
- **Password**: `admin123`

⚠️ **Important**: Change the default password immediately after first login!

## 🗂️ **Blueprint Routes**

### **Authentication (`/auth`)**
- `GET/POST /auth/login` - User login
- `GET /auth/logout` - User logout
- `GET/POST /auth/forgot-password` - Password reset request
- `GET/POST /auth/reset-password/<token>` - Password reset

### **Users (`/users`)**
- `GET /users/profile` - User profile view
- `GET/POST /users/edit-profile` - Edit profile
- `GET/POST /users/change-password` - Change password

### **Admin (`/admin`)**
- `GET /admin/dashboard` - Admin dashboard
- `GET /admin/users` - User management
- `GET /admin/faqs` - FAQ management
- `GET /admin/announcements` - Announcement management
- `GET /admin/reports` - System reports

### **Public (`/`)**
- `GET /` - Homepage
- `GET /announcements` - Public announcements
- `GET /about` - About page

### **Chatbot (`/chatbot`)**
- `GET /chatbot/` - Chatbot interface

## 🔧 Configuration

### **Database Configuration**
The application is now configured to work with XAMPP's MySQL by default:
- **Host**: localhost
- **Port**: 3306
- **User**: root
- **Password**: (empty - default XAMPP setting)
- **Database**: dw08_capstone_db
- **Driver**: PyMySQL (MySQL-Python connector)

**Note**: The application has been migrated from SQLite to MySQL for better performance and scalability.

### **Email Configuration**
For password reset functionality, configure your email settings in the `.env` file or update `config.py`.

## 🚀 Usage

### **For Administrators**
1. **Login**: Access `/auth/login` with your credentials
2. **Dashboard**: View system statistics and quick actions
3. **User Management**: Manage system users and roles
4. **Content Management**: Create and manage FAQs and announcements
5. **Reports**: View system usage and chat statistics

### **For Citizens**
1. **Homepage**: View general information and announcements
2. **Chatbot**: Get assistance through the AI-powered chatbot
3. **Announcements**: Stay updated with municipal news
4. **About**: Learn about the municipality and services

## 🔒 Security Features

- **Password Hashing**: All passwords are securely hashed using Werkzeug
- **Session Management**: Secure session handling with Flask-Login
- **CSRF Protection**: Built-in CSRF protection with Flask-WTF
- **Input Validation**: Comprehensive form validation and sanitization
- **Secure Headers**: Protection against common web vulnerabilities
- **Blueprint Isolation**: Each module is isolated for better security

## 🧪 Testing

To run tests (when implemented):
```bash
python -m pytest tests/
```

## 📝 API Documentation

The system provides RESTful endpoints organized by blueprint:
- **Authentication**: `/auth/*`
- **User Management**: `/users/*`
- **Admin Functions**: `/admin/*`
- **Public Access**: `/`
- **Chatbot**: `/chatbot/*`

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 👥 Authors

- **Your Name** - *Initial work* - [YourGitHub](https://github.com/YourGitHub)

## 🙏 Acknowledgments

- Municipality of Nagcarlan, Laguna
- Flask community for the excellent framework and blueprint architecture
- Bootstrap team for the responsive UI components

## 📞 Support

For support and questions:
- **Email**: admin@nagcarlan.gov.ph
- **Phone**: [Municipality Contact Number]
- **Address**: Municipality of Nagcarlan, Laguna, Philippines

## 🔄 Changelog

### Version 1.1.0
- Restructured to use Flask Blueprint architecture
- Separated authentication into dedicated auth blueprint
- Added user management blueprint
- Improved code organization and maintainability

### Version 1.0.0
- Initial release
- Complete authentication system
- Admin dashboard
- Basic chatbot functionality
- Public portal

---

**Note**: This is a capstone project for educational purposes. Ensure proper security measures are implemented before deploying to production.
