# LLM Report Generator Reference Guide - FinTech Digital Transaction Management System

Copy and paste the prompt in **Section 1** into Gemini, ChatGPT, or Claude to automatically generate your project report. **Section 2** contains the technical specifications of the implementation to ensure absolute accuracy in the generated text.

---

## SECTION 1: Prompt to Copy-Paste into Gemini/ChatGPT

```text
You are an academic assessor and senior software architect. Write a professional, comprehensive academic/technical project report for my college course on the "FinTech-Based Digital Transaction Management System for Non-Banking Financial Organizations (NBFOs)".

The report must be structured using the following sections, written in a formal, highly detailed, and technical tone (approx. 2000-3000 words):

1. EXECUTIVE SUMMARY: High-level overview of the digital ledger system, targeted at NBFO operations, solving financial audit and compliance problems.
2. SYSTEM ARCHITECTURE & MVC PATTERN: Detail the Django MVT (Model-View-Template) backend architecture, the custom session-based multi-role authentication middleware, and why this design was chosen over monolithic/microservices structures.
3. RELATIONAL DATABASE SCHEMA: Write out the detailed MySQL schema showing the four tables (users, customers, loan_requests, transactions) with data types, primary/foreign keys, and constraints. Highlight the choice of DECIMAL(12,2) for financial precision over float/double.
4. SYSTEM SECURITY & FINANCIAL COMPLIANCE LAWS: Thoroughly explain the implementation of:
   a. Soft Deletion Compliance: Why physical deletions are prohibited on customer profiles and how it preserves audit trails.
   b. Ledger Immutability Law: Why transaction records are strict write-once-read-many (WORM) logs, and how Django model hooks enforce this.
   c. Financial Precision: The risk of floating-point rounding errors in financial systems and how Python's Decimal library solves this.
5. FINANCIAL ALGORITHMS & WORKFLOWS: Detailed explanation of:
   a. Strict Two-Step Loan Lifecycle: Customer request -> Operator approval and atomic disbursal (updating outstanding principal and next interest date).
   b. Repayment & Accounting Amortization (U.S. Rule Method): Write out the exact step-by-step mathematical logic where payments clear accumulated interest first before reducing the outstanding principal.
   c. Daily Interest Accrual Command: How the daily midnight cron simulation operates to calculate compound interest and safely transition billing dates across month ends.
6. FRONTEND DESIGN & USER EXPERIENCE (UX): Describe the professional financial design system (deep blues, slates, emerald credits, rose debits, glassmorphism, responsive sidebar layout, collapsible forms) built with Vanilla HTML5, CSS3, and JavaScript.
7. SYSTEM VERIFICATION & TESTING: Detail the automated unit testing suite (5 tests covering soft-delete, ledger immutability, loan disbursal, U.S. Rule amortization, and interest accrual) and how it asserts compliance.
8. CONCLUSION: Strategic benefits of this system for modern digital NBFO compliance.

To write this report, refer strictly to the Technical Project Details provided below.
```

---

## SECTION 2: Technical Project Details (Feed this to the LLM)

### 1. Technology Stack
*   **Backend:** Python 3.11 / Django 6.0.
*   **Database:** MySQL 8.0 (configured using PyMySQL mocking client).
*   **Frontend:** Vanilla HTML5, CSS3 (using custom CSS custom properties, responsive grid system, and keyframe animations), and ES6+ JavaScript.
*   **Authentication:** Custom Session-based authentication using separate session keys (`operator_id` and `customer_id`) rather than Django's default single-model auth, allowing conflict-free logins for operators (Email) and customers (Phone Number).

### 2. Relational Database Schema
*   **`users` (System Operators):**
    *   `user_id` (INT, PK, Auto-Increment)
    *   `name` (VARCHAR(100))
    *   `email` (VARCHAR(100), UNIQUE)
    *   `password` (VARCHAR(255), secure hashed PBKDF2)
    *   `role` (ENUM('admin', 'employee'))
*   **`customers` (Borrower Profiles & Balances):**
    *   `customer_id` (INT, PK, Auto-Increment)
    *   `name` (VARCHAR(100))
    *   `phone_number` (VARCHAR(15), UNIQUE) - Customer login ID
    *   `password` (VARCHAR(255), secure hashed)
    *   `identity_card_tracking` (VARCHAR(50), UNIQUE) - Used as Aadhar Card (exactly 12 digits)
    *   `place_of_living` (VARCHAR(255))
    *   `occupation` (VARCHAR(100))
    *   `dependent_name` (VARCHAR(100))
    *   `dependent_phone_number` (VARCHAR(15))
    *   `outstanding_principal` (DECIMAL(12,2), default 0.00)
    *   `accumulated_interest` (DECIMAL(12,2), default 0.00)
    *   `next_interest_date` (DATE, Nullable)
    *   `monthly_interest_rate` (DECIMAL(5,2), default 2.00)
    *   `status` (ENUM('active', 'inactive'), default 'active')
    *   `created_by` (INT, FK -> `users.user_id`)
*   **`loan_requests` (The Workflow Bridge):**
    *   `request_id` (INT, PK, Auto-Increment)
    *   `customer_id` (INT, FK -> `customers.customer_id`)
    *   `requested_amount` (DECIMAL(12,2))
    *   `status` (ENUM('pending', 'approved', 'rejected'), default 'pending')
*   **`transactions` (The Core Ledger):**
    *   `transaction_id` (INT, PK, Auto-Increment)
    *   `customer_id` (INT, FK -> `customers.customer_id`)
    *   `processed_by` (INT, FK -> `users.user_id`)
    *   `request_id` (INT, FK -> `loan_requests.request_id`, Nullable)
    *   `transaction_type` (ENUM('loan_disbursal', 'repayment'))
    *   `amount` (DECIMAL(12,2))
    *   `payment_mode` (ENUM('cash', 'upi', 'bank_transfer'))
    *   `created_at` (TIMESTAMP, default current_timestamp)

### 3. Compliance & Security Architecture
*   **Soft Deletion Only:** Django's `Customer` model overrides the `delete()` method to raise a `ValidationError` when a physical deletion is attempted. Operators deactivate accounts by setting `status = 'inactive'`, keeping customer data and balances intact for historical audit.
*   **Absolute Immutability:** The `Transaction` model overrides both `save()` (for updates) and `delete()` to raise a `ValidationError` once the primary key is set. This makes transaction entries strictly append-only.
*   **Financial Precision:** System handles all money using Python's `decimal.Decimal` with rounding modes set to `ROUND_HALF_UP` on calculations to avoid floating point math errors (e.g. `0.1 + 0.2 = 0.30000000000000004` which ruins general ledgers).

### 4. Workflows & Mathematical Amortization
*   **Two-Step Loan Lifecycle:**
    1.  Customer submits a loan request.
    2.  Operator reviews. Upon clicking "Disburse", a row lock (`select_for_update`) is acquired within a database transaction block (`transaction.atomic()`). The customer's `outstanding_principal` increases by the loan amount, `next_interest_date` is set to exactly 1 month from today, and an immutable `loan_disbursal` transaction record is generated.
*   **Amortization (U.S. Rule Method):**
    *   Let repayment amount = $P$, accumulated interest = $I$, and outstanding principal = $Pr$.
    *   If $P \leq I$, then interest paid = $P$. New $I = I - P$. Principal remains unchanged.
    *   If $P > I$, then interest paid = $I$. New $I = 0.00$. Remaining payment $P_{\text{rem}} = P - I$. New $Pr = \max(0, Pr - P_{\text{rem}})$.
    *   An immutable `repayment` transaction log is created in the same database transaction.
*   **Interest Accrual Cron Simulation:**
    *   Management command `run_interest_accrual` finds active customers where `next_interest_date == today`.
    *   Calculates: $I_{\text{add}} = Pr \times (rate / 100)$, rounded to 2 decimal places.
    *   Sets $I_{\text{new}} = I + I_{\text{add}}$ and advances `next_interest_date` by exactly 1 month using a custom calendar day check (handling end-of-month dates like Jan 31 -> Feb 28 safely).

### 5. UI/UX Design Palette
*   **Primary Background:** Deep Blue (`#0b0f19`) and dark slate (`#111827`) with blur glassmorphism backdrops (`rgba(17, 24, 39, 0.75)`).
*   **Accents:** Blue (`#3b82f6`) for main buttons, emerald green (`#10b981`) for repayments/credits, and rose red (`#f43f5e`) for liabilities/outstanding principal.
*   **Typography:** Outfit / Plus Jakarta Sans.
*   **Layout:** Dashboard grid featuring sidebar navigation, animated alerts, collapsible KYC forms, and interactive modal dialogs for collecting payments and disbursing loans.
