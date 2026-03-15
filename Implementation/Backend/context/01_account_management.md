# Corporate Policy: Account Identity & Data Governance

## Section 1: Provisioning and Identity Verification
### 1.1 Account Creation Protocol
Access to the Aura Gadget Store ecosystem is contingent upon the successful provisioning of a Unique User Identifier (UUID). Applicants must submit a verified electronic mail address and establish credentials meeting the "Strong Complexity Tier" (minimum 8 characters, inclusive of one (1) numeric character and one (1) non-alphanumeric special character). Account activation remains in a "Pending" state until the system logs a successful verification handshake via the automated confirmation link.

### 1.2 Data Subject Access Requests (DSAR) & Right to Erasure
In compliance with the General Data Protection Regulation (GDPR) and the Storage Limitation Principle, customers may invoke their "Right to Erasure." Upon submission of a formal "Request for Account Deletion" via the secure Privacy Dashboard, the system initiates a thirty (30) day purge cycle. All PII (Personally Identifiable Information) is permanently scrubbed from active production clusters. Note: Transactional metadata and ledger entries are sequestered and retained for a period of seven (7) years to satisfy statutory audit and tax obligations.

## Section 2: Security & Authentication Standards
### 2.1 Credential Recovery (Password Reset)
In the event of credential loss, the "Self-Service Recovery" module issues a Temporary Authorization Token via the registered communication channel. This token is subject to a strict sixty (60) minute expiration TTL (Time-To-Live). Failure to utilize the token within this window requires a re-initialization of the recovery request.

### 2.2 Multi-Factor Authentication (MFA) Requirements
To mitigate unauthorized access, users may opt into Multi-Factor Authentication (MFA). Supported protocols include Time-based One-Time Passwords (TOTP) via RFC 6238 compliant applications (e.g., Google Authenticator) or SMS-based Short Code verification. MFA challenges are triggered upon login attempts from unrecognized IP addresses or new hardware fingerprints.

## Section 3: Communication & Marketing Consent
### 3.1 Preference Management
Modification of Marketing Consent (Newsletters, Digest, Product Announcements) must be performed via the "Communication Preferences" node. Under standard operational SLAs, changes to the global suppression list may require up to forty-eight (48) hours to propagate across all third-party mailing sub-processors.
