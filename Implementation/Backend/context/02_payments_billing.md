# Financial Policy: Transactional Protocols & Billing Standards

## Section 1: Payment Instrumentation & Authorization
### 1.1 Acceptable Tender & Card Processing
The Aura Gadget Store maintains a PCI DSS-compliant gateway for the authorization of credit and debit instruments. Supported issuers include Visa, Mastercard, American Express, and Discover. Transactional authorization occurs at the "Order Finalization" stage; funds are captured upon confirmation of the request.

### 1.2 Alternative Payment Methods (APM)
In addition to conventional banking instruments, the platform supports E-Wallet integrations via PayPal, Apple Pay, Google Pay, and Samsung Pay. Users utilizing APMs are subject to the underlying terms and conditions of the respective provider's service agreement.

### 1.3 Deferred Payment Facilities (BNPL)
Deferred payment options are provisioned via third-party financing partners, including Klarna and Afterpay. Eligibility is determined via a real-time soft credit inquiry. Users may opt for an interest-free "Pay in 4" installment structure or a "Pay in 30" (net-30) deferred billing cycle, subject to the partner's internal underwriting criteria.

## Section 2: Fiscal Documentation & Dispute Mitigation
### 2.1 Receipting & Invoicing Procedures
Upon successful transaction completion, an official fiscal invoice is generated and transmitted to the primary electronic mail address on file. Historical transactional documentation remains accessible for download via the "Account Ledger" (Order History) for a minimum of seven (7) years.

### 2.2 Billing Dispute Protocols
Should a customer identify a discrepant or duplicate charge, they must submit a "Dispute Ticket" inclusive of the unique Transaction ID and verifiable evidence (e.g., banking portal screenshot). Aura Gadget Store reserves a fourteen (14) day window to investigate and reconcile the ledger before issuing an adjustment or reversal.

## Section 3: Value Redemptions & Stored Value Instruments (SVI)
### 3.1 Promotional Discount Logic (Coupons)
Promotional codes are redeemable at the "Checkout" node. System logic enforces a "Single-Use Policy" (one code per transaction) and automatically excludes items categorized as "Limited Edition" or "Final Sale."

### 3.2 Stored Value Instruments (Gift Cards)
Gift cards are classified as Stored Value Instruments. Balance inquiries are performed via the "Digital Wallet" section of the user profile. In the event of a partial balance redemption, the customer is required to fulfill the remaining fiscal obligation using an authorized secondary payment instrument.
