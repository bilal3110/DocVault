# DOC VAULT

DOC VAULT is a responsive frontend document-management portal built with React, Vite, Tailwind CSS, and React Router. It demonstrates account registration, authentication, role-based navigation, document uploading, visibility rules, password-protected files, password-free sharing, and super-admin user management.

> **Important:** This is currently a frontend-only demonstration. Accounts, passwords, permissions, sessions, and file contents are stored in the browser's `localStorage`. It is not suitable for production until authentication, authorization, file storage, and password handling are moved to a secure backend.

## Table of contents

1. [Project objectives](#project-objectives)
2. [Technology stack](#technology-stack)
3. [Installation and commands](#installation-and-commands)
4. [Demo credentials](#demo-credentials)
5. [Project structure](#project-structure)
6. [Application startup](#application-startup)
7. [Routing and protection](#routing-and-protection)
8. [Authentication and sign-up](#authentication-and-sign-up)
9. [Login and logout](#login-and-logout)
10. [User dashboard](#user-dashboard)
11. [Document upload](#document-upload)
12. [Visibility and access rules](#visibility-and-access-rules)
13. [Opening and downloading files](#opening-and-downloading-files)
14. [Editing document settings](#editing-document-settings)
15. [Document filters](#document-filters)
16. [Admin dashboard and management](#admin-dashboard-and-management)
17. [State, storage, and data models](#state-storage-and-data-models)
18. [Components and functions](#components-and-functions)
19. [UI, responsiveness, and animations](#ui-responsiveness-and-animations)
20. [Validation, limitations, and production recommendations](#validation-limitations-and-production-recommendations)

## Project objectives

The project provides two experiences:

- **Regular user:** creates an account, signs in, uploads files, controls visibility, protects public files, grants password-free access, filters documents, downloads accessible files, and manages owned files.
- **Super admin:** signs in with a fixed demo account, views users as cards, creates users, changes credentials, blocks uploads, manages user documents, changes document passwords, and deletes users.

The interface uses a clean document-vault concept with glassmorphism, responsive layouts, accessible labels, and reduced-motion support.

## Technology stack

| Technology | Purpose |
| --- | --- |
| React | Component rendering and local UI state |
| React DOM | Mounts React into the browser DOM |
| React Router DOM | Routes, redirects, navigation, and protected pages |
| Vite | Development server and production bundler |
| Tailwind CSS | CSS processing and utility support |
| `@tailwindcss/vite` | Connects Tailwind to Vite |
| Lucide React | SVG icons throughout the UI |
| Browser `localStorage` | Frontend-only persistence |
| Browser `FileReader` | Converts files to Base64 data URLs |
| Web Crypto API | Creates IDs with `crypto.randomUUID()` |

Tailwind is imported through `@import "tailwindcss"` in `src/styles/index.css`. The current visual system mainly uses readable custom classes in that file, keeping layouts, effects, responsive rules, and animations centralized.

## Installation and commands

Requirements: Node.js 18+, npm, and a modern browser.

```bash
# Install packages
npm install

# Start development mode
npm run dev

# Create an optimized production build
npm run build

# Preview the production build
npm run preview
```

Vite normally serves development at `http://localhost:5173`. Production output is generated in `dist/`.

## Demo credentials

```text
Username: admin
Password: admin
```

`admin` is reserved and cannot be registered as a normal username.

## Project structure

```text
doc_vault/
├── index.html
├── package.json
├── vite.config.js
├── README.md
└── src/
    ├── main.jsx
    ├── App.jsx
    ├── components/
    │   ├── auth/AuthLayout.jsx
    │   ├── auth/ProtectedRoute.jsx
    │   ├── layout/AppShell.jsx
    │   └── ui/FormField.jsx
    ├── context/
    │   ├── AuthContext.jsx
    │   └── DocumentContext.jsx
    ├── pages/
    │   ├── auth/LoginPage.jsx
    │   ├── auth/SignupPage.jsx
    │   ├── dashboard/DashboardPage.jsx
    │   └── admin/UsersPage.jsx
    └── styles/index.css
```

- `components/` contains reusable presentation, layout, and route guards.
- `context/` contains application-wide authentication and document state.
- `pages/` contains route screens and feature-specific modal components.
- `styles/` contains the visual system, responsive behavior, glass effects, and animations.

## Application startup

`src/main.jsx` starts the app:

1. `createRoot()` finds `#root` in `index.html`.
2. `StrictMode` enables additional React development checks.
3. `BrowserRouter` enables client-side navigation.
4. `AuthProvider` loads accounts and the active session.
5. `DocumentProvider` loads document records.
6. `App` renders the correct route.

The provider nesting allows all pages to use both `useAuth()` and `useDocuments()`.

## Routing and protection

Routes are declared in `src/App.jsx`.

| Route | Screen | Access |
| --- | --- | --- |
| `/` | Redirect | Resolves destination from session and role |
| `/login` | `LoginPage` | Signed-out visitors |
| `/signup` | `SignupPage` | Signed-out visitors |
| `/dashboard` | `DashboardPage` | Authenticated users |
| `/admin/users` | `UsersPage` | Super admin only |
| Unknown path | Redirect | Returns through `/` |

`App()` reads `currentUser` from `useAuth()`:

- No session → `/login`
- Admin → `/admin/users`
- Regular user → `/dashboard`

`ProtectedRoute({ adminOnly, children })`:

1. Redirects unauthenticated visitors to `/login`.
2. Redirects non-admin users away from admin routes.
3. Otherwise renders `children` or React Router's `<Outlet />`.

This is client-side navigation protection. A production backend must enforce the same rules for every API request.

## Authentication and sign-up

Authentication lives in `src/context/AuthContext.jsx`. `AuthProvider` owns `users`, `currentUser`, and all account operations. `useAuth()` exposes that context and throws an explanatory error when called outside the provider.

### `readStorage(key, fallback)`

Safely reads and parses JSON from `localStorage`. Missing or invalid values return the provided fallback instead of crashing the app.

### Complete sign-up flow

1. The visitor opens `/signup`.
2. `SignupPage` collects full name, username, email, and password.
3. `useState` stores controlled form values.
4. `update(field)` produces the change handler for each input.
5. `handleSubmit(event)` prevents a browser refresh.
6. It requires a password of at least six characters.
7. It calls `signup(form)`.
8. `signup()` trims and lowercases the username and email.
9. It rejects `admin`, duplicate usernames, and duplicate emails.
10. It creates an ID with `crypto.randomUUID()`.
11. It creates the user with `role: "user"` and `canUpload: true`.
12. It updates React state and saves the users array.
13. The visitor is redirected to `/login`.

Registration deliberately does not sign the user in automatically. The intended journey is sign up, then log in.

## Login and logout

### Login flow

1. `LoginPage` collects username and password.
2. `handleSubmit()` clears old errors and calls `login()`.
3. `login()` normalizes the username.
4. `admin/admin` creates the built-in admin session.
5. Other credentials are matched against registered users.
6. Invalid credentials throw an error displayed by the form.
7. Valid credentials create a session object without the password.
8. The session is saved in `localStorage`.
9. Admin goes to `/admin/users`; a regular user goes to `/dashboard`.

The session includes `canUpload`, allowing the dashboard to disable uploads for blocked accounts.

### Logout flow

`logout()` sets `currentUser` to `null` and removes the stored session. The protected route rerenders and returns the visitor to `/login`.

## User dashboard

`DashboardPage` receives `currentUser` and `users` from `useAuth()`, plus document data and operations from `useDocuments()`.

It contains:

- Upload action and blocked-upload state
- Public, Private, and Free access filter panels
- Document cards
- Upload modal
- Password unlock modal
- Owner file-settings modal

If `currentUser.canUpload === false`, the upload action is disabled and displays **Uploads blocked**.

## Document upload

`UploadModal` implements the upload experience.

1. The user selects **Upload document**.
2. `showUpload` becomes `true` and renders the modal.
3. The user chooses a local file.
4. The user selects Private or Public.
5. Private requires no document password or access list.
6. Public requires a four-character password during initial upload.
7. The owner can select users for password-free access.
8. `submit()` verifies that a file exists and is at most 2 MB.
9. `readFile(file)` uses `FileReader.readAsDataURL()`.
10. `uploadDocument()` adds an ID and timestamp.
11. `saveDocuments()` updates state and storage.
12. The modal closes and the card appears in the correct filter.

### Upload helper functions

- `formatBytes(bytes)` converts file sizes into B, KB, or MB.
- `readFile(file)` wraps `FileReader` in a Promise and returns a Base64 data URL.
- `UploadModal.toggleUser(userId)` adds or removes users from direct access.

The 2 MB limit protects the small browser storage quota. Production files should use object storage.

## Visibility and access rules

| State | Who sees it? | Who opens it? |
| --- | --- | --- |
| Private | Owner only | Owner only |
| Public with password | Every signed-in user | Owner, selected users, or correct password |
| Public without password | Every signed-in user | Every signed-in user |
| Public with direct access | Every signed-in user | Selected users bypass the password |

The owner always has password-free access.

`visibleDocuments` is memoized and includes documents owned by the current user or marked public. Other users' private files never enter the regular-user card list.

`canOpenWithoutPassword(document)` returns true when the current user owns the document, the document has no password, or the current user ID appears in `allowedUserIds`.

## Opening and downloading files

### `openDocument(document)`

Checks `canOpenWithoutPassword()`. Direct access calls `downloadDocument()`. Otherwise it clears old errors and opens the password dialog.

### `unlockDocument(event)`

Compares the entered value with `activeDocument.password`. A mismatch displays **Incorrect document password**; a match downloads the file.

### `downloadDocument(document)`

Creates a temporary `<a>`, assigns the stored data URL to `href`, sets the original name through the `download` attribute, and programmatically clicks it.

## Editing document settings

Owners receive a pencil action on every owned file. It opens `EditDocumentModal`, where they can:

- Switch between Private and Public
- Set, change, or remove a public-file password
- Grant password-free access
- Revoke password-free access

`submit()` calls `updateDocumentSettings(documentId, settings, ownerId)`. Private settings automatically clear the password and access list. The context method matches both the document and owner IDs, keeping this operation owner-scoped.

`toggleUser(userId)` removes an already-selected ID or adds an unselected one.

## Document filters

`activeFilter` selects one of three memoized document views:

- **Public:** every visible public document, including the user's own.
- **Private:** private documents owned by the current user.
- **Free access:** public documents owned by another user that explicitly include the current user in `allowedUserIds`.

`filterCounts` calculates live totals for each panel. `useMemo()` prevents unnecessary derived-list calculations when dependencies have not changed.

## Admin dashboard and management

`UsersPage` is available only at `/admin/users`. It shows a total count, Create user action, and responsive cards containing name, username, email, join date, and upload status.

Cards support mouse and keyboard activation. Enter or Space opens `ManageUserModal`. The fixed super-admin is not stored in the users array, so it does not appear as a card.

### Create user

`CreateUserModal` calls the same `signup()` function used by public registration, so it receives the same normalization, validation, generated ID, role, and default upload permission.

### Change username or password

`saveUser(event)`:

1. Requires six characters when a new password is supplied.
2. Calls `updateUser(user.id, updates)`.
3. Leaves the existing password unchanged when the field is blank.
4. Clears the password input after success.

`updateUser()` rejects the reserved admin name and duplicate usernames.

### Block or restore uploads

The admin toggles `canUpload`. `false` disables user upload actions; `true` restores them. A new login creates a session with the latest value.

### Delete user

`removeUser(userId)` performs a cascade after confirmation:

1. `removeDocumentsByOwner()` deletes all owned documents.
2. `deleteUser()` removes the account.
3. The modal closes.

### Manage user files

The modal lists documents owned by the selected user. Admin can:

- Delete one file with `adminRemoveDocument(documentId)`.
- Change a public-file password using `updateDocumentPassword()`.
- Grant or revoke password-free access for individual users on a public file.

The per-file **Access** control opens a registered-user checklist. `adminUpdateDocumentAccess(documentId, allowedUserIds)` saves the selected IDs to the document. The password action requires at least four characters. Destructive operations require confirmation.

## State, storage, and data models

The app uses React Context plus `useState`.

| Storage key | Contents |
| --- | --- |
| `accessly_users` | Registered regular users |
| `accessly_session` | Active session |
| `accessly_documents` | Metadata, permissions, passwords, and Base64 file data |

The keys retain the original `accessly_*` names to preserve browser data created before the DOC VAULT rebrand.

### User model

```js
{
  id: "generated-uuid",
  name: "Alex Morgan",
  username: "alexmorgan",
  email: "alex@example.com",
  password: "plain-text-demo-password",
  role: "user",
  canUpload: true,
  createdAt: "ISO timestamp"
}
```

### Session model

```js
{
  id: "generated-uuid",
  name: "Alex Morgan",
  username: "alexmorgan",
  email: "alex@example.com",
  role: "user",
  canUpload: true
}
```

### Document model

```js
{
  id: "generated-uuid",
  name: "proposal.pdf",
  type: "application/pdf",
  size: 125000,
  dataUrl: "data:application/pdf;base64,...",
  visibility: "public", // or "private"
  password: "optional-password",
  allowedUserIds: ["user-id-1"],
  ownerId: "owner-id",
  ownerName: "Alex Morgan",
  createdAt: "ISO timestamp"
}
```

`AuthProvider` initializes users/session from storage. `DocumentProvider` calls `readDocuments()`. Every document mutation creates a new array, and `saveDocuments()` updates React state and storage together.

## Components and functions

### Authentication context

| Function | Responsibility |
| --- | --- |
| `readStorage()` | Safely parses stored JSON |
| `AuthProvider()` | Owns/provides account and session state |
| `signup()` | Validates and creates users |
| `login()` | Validates credentials and creates a session |
| `logout()` | Clears the session |
| `updateUser()` | Changes credentials or upload permission |
| `deleteUser()` | Removes an account |
| `useAuth()` | Reads authentication context |

### Document context

| Function | Responsibility |
| --- | --- |
| `readDocuments()` | Loads stored documents safely |
| `DocumentProvider()` | Owns/provides document state |
| `saveDocuments()` | Synchronizes state and storage |
| `uploadDocument()` | Adds ID/timestamp and saves a file |
| `removeDocument()` | Owner-scoped deletion |
| `adminRemoveDocument()` | Admin deletion by document ID |
| `removeDocumentsByOwner()` | Cascading user cleanup |
| `updateDocumentPassword()` | Admin password update |
| `updateDocumentSettings()` | Owner visibility/password/access update |
| `adminUpdateDocumentAccess()` | Admin grant/revoke direct file access |
| `useDocuments()` | Reads document context |

### Shared components

| Component | Responsibility |
| --- | --- |
| `AuthLayout` | Animated shared login/sign-up presentation |
| `ProtectedRoute` | Session and admin-role route guard |
| `AppShell` | Sidebar, navigation, profile, header, logout |
| `FormField` | Reusable labeled input and error text |

### Pages and feature components

| Component | Responsibility |
| --- | --- |
| `LoginPage` | Credentials and role redirect |
| `SignupPage` | Registration and validation |
| `DashboardPage` | User document workspace |
| `UploadModal` | Upload visibility/password/access setup |
| `EditDocumentModal` | Owner file settings |
| Unlock dialog | Protected-file password validation |
| `UsersPage` | Admin users dashboard |
| `CreateUserModal` | Admin account creation |
| `ManageUserModal` | Credentials, permissions, files, deletion |

## UI, responsiveness, and animations

`src/styles/index.css` contains the full visual system.

The authentication experience includes a desktop split layout, glassmorphism form card, animated ambient light orbs, subtle grid, staged content entrances, animated shield, and live status indicator.

The application includes a desktop sidebar, top profile bar, responsive card grids, small-screen bottom navigation, mobile bottom-sheet dialogs, focus-visible keyboard states, and status/visibility/access badges.

| Animation | Effect |
| --- | --- |
| `pageReveal` | Fades in authentication |
| `storySlide` | Slides in brand story |
| `glassReveal` | Blur/scale/translate glass-card reveal |
| `riseIn` | Staggered content entrance |
| `fadeDown` | Brand entrance |
| `appEntrance` | Signed-in app reveal |
| `orbFloatOne/Two` | Ambient background movement |
| `shieldPulse` | Vault icon movement |
| `livePulse` | Secure-status pulse |

`prefers-reduced-motion: reduce` minimizes animations and transitions for accessibility.

## Validation, limitations, and production recommendations

### Current validation

- Required HTML form fields
- Email input type validation
- Six-character user passwords
- Reserved admin username
- Duplicate username/email checks
- Invalid-login messages
- 2 MB file limit
- Four-character initial public-file passwords
- Incorrect file-password feedback
- Four-character admin password changes
- Confirmation before destructive admin actions
- Safe JSON parsing fallbacks
- Optional chaining for older file records

### Frontend-only limitations

1. User and document passwords are plain text in `localStorage`.
2. File contents are Base64 strings in `localStorage`.
3. Browser JavaScript permission checks can be bypassed with developer tools.
4. Admin credentials are visible in frontend source.
5. There are no server-issued sessions or secure cookies.
6. Data is not synchronized between browsers or devices.
7. Browser storage has a small quota.
8. An existing session may require a new login to receive an updated `canUpload` value.

Never use this implementation for sensitive or real user files.

### Production recommendations

- Add a backend API and PostgreSQL database.
- Hash user passwords with Argon2id or bcrypt.
- Use secure HTTP-only same-site session cookies.
- Store files in S3, R2, Azure Blob Storage, or equivalent.
- Enforce role and document authorization server-side.
- Use signed short-lived download URLs.
- Add TLS, encryption at rest, quotas, malware scanning, and audit logs.
- Add password reset and email verification.
- Add search, sorting, pagination, and server-side filtering.
- Add unit, integration, accessibility, and end-to-end tests.

## End-to-end flow summary

```text
Visitor opens DOC VAULT
        |
        +--> No session --> Sign up --> Login
        |
        +--> Admin session --> User cards
        |                       +--> Create/edit/block/delete user
        |                       +--> Change/delete user files
        |
        +--> User session --> Document dashboard
                                +--> Upload private --> Owner only
                                +--> Upload public --> Password/direct access
                                +--> Filter public/private/free access
                                +--> Open --> Direct access or password --> Download
                                +--> Pencil --> Visibility/password/access settings
                                +--> Trash --> Owner-scoped deletion
```

DOC VAULT is a complete interactive frontend prototype. Its context APIs and component boundaries allow the browser storage layer to be replaced by a secure backend later without rebuilding the entire interface.
