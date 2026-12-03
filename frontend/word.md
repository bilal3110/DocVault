# DOC VAULT — Project Report

## Introduction

DOC VAULT is a frontend document-management application that allows registered users to upload, organize, protect, and share files. Users can mark documents as public or private, protect public documents with an optional password, and grant selected users password-free access. A super administrator can manage users, upload permissions, credentials, files, and document access. The current implementation is a React-based prototype that stores data in the browser and demonstrates the complete user interface and workflow.

## 1. Problem Statement

Users often need a simple system for storing documents while controlling who can discover and open them. Common file-sharing methods may provide insufficient visibility controls, unclear access permissions, or limited administrative oversight. DOC VAULT addresses this need by providing one interface for private storage, protected public sharing, direct user access, and centralized user administration.

## 2. Project Objectives

The main objectives are to:

- Provide secure-looking registration and login workflows.
- Allow users to upload and manage documents.
- Support public and private document visibility.
- Protect public documents with optional passwords.
- Grant or revoke password-free access for selected users.
- Provide role-based user and administrator dashboards.
- Allow administrators to manage accounts, uploads, documents, and access.
- Maintain a clean, responsive, and accessible interface.

## 3. Project Scope

The current scope covers a frontend prototype built with React. It includes authentication screens, protected routes, document uploads up to 2 MB, file filtering, document-password verification, user-specific permissions, and administrative controls. Data is stored in browser `localStorage`. Backend APIs, databases, cloud file storage, email verification, server-side authorization, and production encryption are outside the current implementation scope.

## 4. Confidentiality, Integrity and Availability (CIA Triad)

### Confidentiality

Private documents are displayed only to their owners. Public documents may use passwords, while selected users may receive password-free access. In production, confidentiality must also include encrypted storage, secure sessions, and server-side authorization.

### Integrity

Owner IDs and access lists determine who may modify document settings. Administrative operations are restricted to the admin route. A production system should add database constraints, audit logs, digital signatures, and server-side validation to prevent unauthorized modification.

### Availability

The frontend provides immediate local access when browser data is available. However, `localStorage` can be cleared or exceed its quota. A production version should use redundant cloud storage, database backups, monitoring, and disaster-recovery procedures.

## 5. Asset, Threat and Vulnerability Analysis

### Assets

- User identities and login credentials
- Uploaded document contents
- Document passwords
- Visibility and access permissions
- User sessions
- Administrative privileges

### Threats

- Unauthorized account or document access
- Credential theft
- Malicious file uploads
- Permission manipulation
- Data deletion or corruption
- Administrator account compromise

### Current vulnerabilities

- Passwords and files are stored in browser `localStorage`.
- Permission checks run in client-side JavaScript.
- Admin credentials exist in the frontend source.
- No server verifies identities or authorization.
- Browser storage has limited capacity and no reliable backup.

## 6. Possible Security Attacks

- **Cross-site scripting (XSS):** malicious scripts could read browser storage.
- **Credential theft:** plain-text stored passwords may be exposed.
- **Privilege escalation:** client-side roles could be modified using developer tools.
- **Broken access control:** manipulated frontend data could bypass UI restrictions.
- **Brute-force attacks:** repeated password attempts are not currently rate-limited.
- **Malicious uploads:** unsafe files could be uploaded without server-side scanning.
- **Data tampering:** local document metadata and permissions can be manually changed.
- **Denial of service:** large or repeated files could exhaust browser or server storage.

## 7. Proposed System

The proposed production system will use a React frontend connected to a secure backend API. User and permission data will be stored in a relational database, while documents will be stored in secure cloud object storage. The backend will authenticate every request, enforce ownership and role rules, generate short-lived file links, record audit events, and prevent the browser from directly controlling authorization decisions.

## 8. Cryptographic Techniques

The production system should apply:

- Argon2id or bcrypt for hashing account passwords.
- TLS/HTTPS for encrypting data in transit.
- AES-256 or provider-managed encryption for files at rest.
- Cryptographically secure session identifiers.
- Signed, short-lived URLs for downloading documents.
- Secure random tokens for password reset and email verification.
- Optional file hashing, such as SHA-256, to verify file integrity.

The current prototype does not yet implement production cryptography.

## 9. Authentication and Access Control

Regular users sign up and log in with a username and password. The demo super-admin uses `admin/admin`. React Router protects authenticated and admin-only pages. Document access is based on ownership, visibility, optional passwords, and `allowedUserIds`.

The production version should use hashed credentials, secure HTTP-only session cookies, multi-factor authentication for administrators, server-side role-based access control, document-level authorization, session expiration, rate limiting, and account lockout policies.

## 10. Tools and Technologies Used

| Tool or technology | Purpose |
| --- | --- |
| React | Component-based user interface |
| React DOM | Browser rendering |
| React Router DOM | Navigation and protected routes |
| Vite | Development server and production build |
| Tailwind CSS | Styling support |
| Custom CSS | Glassmorphism, layouts, responsiveness, and animations |
| Lucide React | Interface icons |
| React Context | Shared authentication and document state |
| `localStorage` | Prototype data persistence |
| FileReader API | Converts files to Base64 data URLs |
| Web Crypto API | Generates unique IDs |

## 11. Project Folder Structure

```text
src/
├── components/
│   ├── auth/          # Authentication layout and route protection
│   ├── layout/        # Shared application shell
│   └── ui/            # Reusable form components
├── context/
│   ├── AuthContext.jsx
│   └── DocumentContext.jsx
├── pages/
│   ├── auth/          # Login and sign-up pages
│   ├── dashboard/     # User document dashboard
│   └── admin/         # User and file administration
├── styles/            # Global styling and animations
├── App.jsx            # Application routes
└── main.jsx           # Application entry point and providers
```

## 12. Functions Used and Their Purpose

| Function | Purpose |
| --- | --- |
| `signup()` | Validates and registers a user |
| `login()` | Checks credentials and creates a session |
| `logout()` | Removes the active session |
| `updateUser()` | Changes username, password, or upload permission |
| `deleteUser()` | Deletes a registered user |
| `uploadDocument()` | Saves a new document record |
| `removeDocument()` | Deletes an owner-controlled document |
| `updateDocumentSettings()` | Changes visibility, password, and direct access |
| `adminRemoveDocument()` | Allows admin document deletion |
| `adminUpdateDocumentAccess()` | Allows admin to grant or revoke file access |
| `removeDocumentsByOwner()` | Deletes all files when a user is removed |
| `readFile()` | Converts an uploaded file into a data URL |
| `downloadDocument()` | Opens or downloads stored file data |
| `canOpenWithoutPassword()` | Determines whether a password can be bypassed |
| `ProtectedRoute()` | Restricts authenticated and admin-only routes |

## 13. Practical Implementation

The application starts by loading users, documents, and the current session from browser storage. A new user completes registration and then logs in. The user dashboard filters documents into Public, Private, and Free access panels. During upload, the user selects visibility, assigns a password for a public file, and optionally grants direct access.

An owner can edit document visibility, remove or set a password, change direct-access users, download files, or delete owned files. The administrator dashboard displays user cards and provides controls for creating accounts, changing credentials, blocking uploads, managing document passwords and access, deleting files, and deleting users with their documents.

## 14. Testing Plan

Testing should include:

- Successful and failed registration cases
- Duplicate username and email validation
- Regular and administrator login
- Protected-route redirects
- Upload size and password validation
- Public, private, and free-access filtering
- Correct and incorrect document-password attempts
- Granting and revoking file access
- Owner-only edit and delete operations
- Admin user creation, editing, blocking, and deletion
- Cascading document deletion with user deletion
- Browser refresh and session persistence
- Responsive layouts on mobile, tablet, and desktop
- Keyboard navigation and reduced-motion behavior
- Security tests for XSS, broken access control, brute force, and malicious uploads in the production system

## 15. Future Enhancements

- Secure backend API and PostgreSQL database
- Cloud object storage for documents
- Hashed passwords and secure session cookies
- Multi-factor authentication
- Email verification and password recovery
- File encryption, antivirus scanning, and integrity hashes
- Audit logs and administrator activity history
- Search, sorting, tags, folders, and pagination
- Document previews and version history
- Expiring links and time-limited access permissions
- Notifications when access is granted or revoked
- Automated unit, integration, accessibility, and end-to-end tests

## 16. Conclusion

DOC VAULT demonstrates a complete frontend workflow for controlled document storage and sharing. It combines user authentication, public and private visibility, password protection, direct access permissions, and centralized administration in a responsive interface. The prototype provides a strong foundation, but its browser-based storage and client-side authorization must be replaced with secure backend services before handling real or sensitive information.

## 17. Complete Source Folder Structure and Responsibilities

```text
src/
├── main.jsx
├── App.jsx
├── components/
│   ├── auth/
│   │   ├── AuthLayout.jsx
│   │   └── ProtectedRoute.jsx
│   ├── layout/
│   │   └── AppShell.jsx
│   └── ui/
│       └── FormField.jsx
├── context/
│   ├── AuthContext.jsx
│   └── DocumentContext.jsx
├── pages/
│   ├── auth/
│   │   ├── LoginPage.jsx
│   │   └── SignupPage.jsx
│   ├── dashboard/
│   │   └── DashboardPage.jsx
│   └── admin/
│       └── UsersPage.jsx
└── styles/
    └── index.css
```

### `src/`

The `src` folder contains all application source code. It separates startup configuration, reusable components, shared state, route-level pages, business functionality, and styling. This organization keeps authentication, documents, administration, and interface code independent and easier to maintain.

### `src/main.jsx`

This is the application entry point. It is responsible for:

- Finding the `root` element in `index.html`.
- Mounting the React application with `createRoot()`.
- Enabling React development checks through `StrictMode`.
- Wrapping the application in `BrowserRouter` for client-side navigation.
- Wrapping routes in `AuthProvider` and `DocumentProvider`.
- Importing the global stylesheet.

The provider order makes authentication and document state available throughout the application.

### `src/App.jsx`

This file defines the application's complete route structure. It is responsible for:

- Redirecting signed-out users to `/login`.
- Redirecting regular users to `/dashboard`.
- Redirecting the super admin to `/admin/users`.
- Connecting routes to Login, Signup, Dashboard, and Admin pages.
- Applying `ProtectedRoute` to authenticated pages.
- Applying admin-only protection to the admin dashboard.
- Redirecting unknown URLs back to the correct starting page.

### `src/components/`

This folder contains reusable components that are shared by multiple pages. Components are divided by responsibility so route pages do not repeatedly implement the same layouts or controls.

### `src/components/auth/`

This folder contains components specifically related to authentication presentation and route authorization.

#### `src/components/auth/AuthLayout.jsx`

`AuthLayout` provides the shared visual structure for login and signup. It is responsible for:

- Displaying DOC VAULT branding.
- Rendering the animated brand-story panel.
- Rendering the glassmorphism form card.
- Displaying floating ambient background elements.
- Changing headings and descriptions according to login or signup mode.
- Providing navigation between login and signup.
- Providing the mobile authentication header.
- Rendering the page-specific form through the `children` prop.

This prevents LoginPage and SignupPage from duplicating their main visual layout.

#### `src/components/auth/ProtectedRoute.jsx`

`ProtectedRoute` controls access to protected pages. It is responsible for:

- Reading the active session with `useAuth()`.
- Redirecting unauthenticated visitors to `/login`.
- Checking the `adminOnly` property for restricted routes.
- Redirecting regular users away from admin pages.
- Rendering a child component or React Router's `Outlet` when access is allowed.

This is a frontend route guard and must be supported by server-side authorization in production.

### `src/components/layout/`

This folder contains shared layouts used after authentication.

#### `src/components/layout/AppShell.jsx`

`AppShell` provides the common dashboard structure for regular users and the administrator. It is responsible for:

- Rendering the DOC VAULT sidebar and logo.
- Showing the correct navigation item for the current role.
- Displaying the page title and subtitle.
- Displaying the user's initials, name, username, or admin role.
- Providing the Sign out button.
- Calling `logout()` when the user signs out.
- Rendering each page's main content through `children`.
- Adapting the navigation to a mobile bottom bar through CSS.

### `src/components/ui/`

This folder contains small, reusable interface controls.

#### `src/components/ui/FormField.jsx`

`FormField` is a reusable labeled input component. It is responsible for:

- Connecting a label to an input through the input ID.
- Passing input properties such as type, value, placeholder, and change handler.
- Applying an error class when validation fails.
- Displaying accessible error text with `role="alert"`.

It is currently used by LoginPage and SignupPage to keep form markup consistent.

### `src/context/`

This folder contains React Context providers. These providers manage information required by multiple unrelated components and prevent excessive prop passing.

#### `src/context/AuthContext.jsx`

`AuthContext` manages users and the current session. It is responsible for:

- Loading user and session data from `localStorage`.
- Registering users with `signup()`.
- Validating user and admin credentials with `login()`.
- Creating and persisting the active session.
- Clearing the session with `logout()`.
- Updating usernames, passwords, and upload permission with `updateUser()`.
- Deleting users with `deleteUser()`.
- Rejecting the reserved `admin` username.
- Rejecting duplicate usernames and email addresses.
- Exposing state and functions through `AuthProvider`.
- Providing the `useAuth()` custom hook.

The file uses the storage keys `accessly_users` and `accessly_session` to preserve data created before the DOC VAULT rebrand.

#### `src/context/DocumentContext.jsx`

`DocumentContext` manages document data and permissions. It is responsible for:

- Loading documents from `localStorage`.
- Synchronizing React document state with browser storage.
- Creating document IDs and timestamps during upload.
- Deleting documents through owner-scoped operations.
- Allowing administrators to delete documents.
- Deleting all documents owned by a deleted user.
- Updating a document password.
- Updating visibility, password, and access settings for an owner.
- Allowing administrators to grant or revoke direct file access.
- Exposing document state and operations through `DocumentProvider`.
- Providing the `useDocuments()` custom hook.

All document records are currently stored under `accessly_documents`.

### `src/pages/`

This folder contains route-level screens. Each subfolder represents a major application feature or user role.

### `src/pages/auth/`

This folder contains pages used before authentication.

#### `src/pages/auth/LoginPage.jsx`

`LoginPage` implements the login workflow. It is responsible for:

- Maintaining username and password form state.
- Calling `login()` from AuthContext.
- Displaying invalid-credential errors.
- Redirecting regular users to `/dashboard`.
- Redirecting the super admin to `/admin/users`.
- Displaying the demo administrator credentials.
- Rendering the form inside `AuthLayout`.

Its `handleSubmit()` function prevents the default browser form submission and controls the complete authentication attempt.

#### `src/pages/auth/SignupPage.jsx`

`SignupPage` implements public registration. It is responsible for:

- Collecting full name, username, email, and password.
- Maintaining controlled input state.
- Requiring a password of at least six characters.
- Calling `signup()` from AuthContext.
- Displaying duplicate or reserved-user errors.
- Redirecting successful registrations to `/login`.
- Rendering the registration form inside `AuthLayout`.

The `update(field)` helper creates reusable change handlers for each form property.

### `src/pages/dashboard/`

This folder contains the regular-user document workspace.

#### `src/pages/dashboard/DashboardPage.jsx`

`DashboardPage` implements most document functionality. It is responsible for:

- Displaying Public, Private, and Free access filters.
- Calculating visible and filtered documents with `useMemo()`.
- Displaying live document counts.
- Disabling uploads for blocked users.
- Opening the upload modal.
- Rendering document cards with visibility and access status.
- Checking whether a user can open a document without a password.
- Displaying the password dialog for protected public documents.
- Downloading accessible document data.
- Allowing owners to delete files.
- Allowing owners to open file settings through the pencil icon.

This file also contains the following feature components and helpers:

##### `formatBytes(bytes)`

Converts raw byte values into readable B, KB, or MB labels.

##### `readFile(file)`

Uses the FileReader API to convert an uploaded file into a Base64 data URL that can be stored in browser storage.

##### `canOpenWithoutPassword(document)`

Allows direct access when the current user owns the document, the document has no password, or the user's ID exists in the direct-access list.

##### `openDocument(document)`

Downloads directly when access is available or opens the password dialog when verification is required.

##### `downloadDocument(document)`

Creates a temporary download link using the stored file data and original filename.

##### `unlockDocument(event)`

Verifies the entered document password and displays an error for incorrect values.

##### `UploadModal`

Handles file selection, the 2 MB size limit, Private/Public visibility, initial public password validation, and selection of password-free users.

##### `EditDocumentModal`

Allows a file owner to change visibility, set or remove the optional public password, grant access, revoke access, and save the new document settings.

### `src/pages/admin/`

This folder contains administrator-only functionality.

#### `src/pages/admin/UsersPage.jsx`

`UsersPage` implements the complete administrator dashboard. It is responsible for:

- Displaying the total registered-user count.
- Displaying users as responsive cards.
- Showing usernames, emails, join dates, and upload status.
- Supporting mouse and keyboard card selection.
- Opening user-management settings.
- Creating new users.
- Updating user credentials.
- Blocking or restoring document uploads.
- Deleting users and their owned documents.
- Listing documents owned by a selected user.
- Changing public-document passwords.
- Deleting individual user documents.
- Granting or revoking password-free document access.

This file also contains:

##### `CreateUserModal`

Allows the administrator to create a regular account using the same validation and `signup()` operation as public registration.

##### `ManageUserModal`

Provides controls for username changes, password changes, upload blocking, user deletion, document deletion, document-password changes, and per-file access management.

##### `removeUser(userId)`

Performs cascading deletion by removing all documents owned by the user before deleting the account.

##### `openAccessManager(document)`

Opens or closes a public document's access panel and initializes its selected-user list.

##### `toggleFileAccess(documentId, userId)`

Adds or removes a user from the selected password-free access list.

##### `saveFileAccess(documentId)`

Calls the document context to save the administrator's updated access list.

### `src/styles/`

This folder contains application styling.

#### `src/styles/index.css`

This is the global stylesheet and visual design system. It is responsible for:

- Importing Tailwind CSS.
- Defining global colors, typography, spacing, and element behavior.
- Styling the login and signup layouts.
- Creating glassmorphism effects.
- Creating ambient animated backgrounds.
- Styling the sidebar, header, navigation, and profile area.
- Styling document filters and document cards.
- Styling user cards and admin-management controls.
- Styling upload, password, access, and account modals.
- Providing desktop, tablet, and mobile layouts.
- Providing keyboard focus states.
- Defining page, card, logo, orb, and status animations.
- Reducing motion when `prefers-reduced-motion` is enabled.

The stylesheet acts as the project's centralized design system and keeps presentation rules separate from application logic.
