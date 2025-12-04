```python
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from tau2.domains.retail.utils import RETAIL_DB_PATH
from tau2.environment.db import DB


# Enumerations
AccountKind = Literal["checking", "savings"]
AccountStatus = Literal["open", "frozen", "closed"]

CardNetwork = Literal["visa", "mastercard"]

TxnKind = Literal["deposit", "withdrawal", "transfer", "bill_pay", "card_payment"]
TxnDirection = Literal["debit", "credit"]
TxnChannel = Literal["branch", "mobile", "web", "atm"]
TxnStatus = Literal["pending", "posted", "reversed", "failed"]

LoanProduct = Literal["personal", "auto", "mortgage", "credit_line"]
RateType = Literal["fixed", "variable"]
LoanState = Literal["active", "delinquent", "paid_off", "charged_off"]

BeneficiaryType = Literal["person", "business"]
BeneficiaryPurpose = Literal["payroll", "rent", "family_support", "vendor"]
RecurringFrequency = Literal["weekly", "monthly"]
VerificationStatus = Literal["pending", "verified", "failed"]
VerificationMethod = Literal["micro_deposits", "document", "open_banking"]

LoanChargeKind = Literal["origination_fee", "late_fee", "prepayment_penalty"]


class MailingAddress(BaseModel):
    """Represents a mailing or physical address"""

    line_one: str = Field(description="Primary address line")
    line_two: str = Field(description="Secondary address line")
    municipality: str = Field(description="City or municipality")
    nation: str = Field(description="Country name")
    province: str = Field(description="State or province")
    postal_code: str = Field(description="Postal or ZIP code")


class ClientIdentity(BaseModel):
    """Identity details for a client"""

    given: str = Field(description="Client's given (first) name")
    family: str = Field(description="Client's family (last) name")
    date_of_birth: str = Field(description="Client's date of birth (ISO-8601)")
    national_id: str = Field(description="National identification number")


class ClientContact(BaseModel):
    """Contact information for a client"""

    email: str = Field(description="Client's contact email")
    phone: str = Field(description="Client's contact phone number")
    address: MailingAddress = Field(description="Client's registered mailing address")


class BankAccount(BaseModel):
    """Represents a bank account held by a client"""

    account_ref: str = Field(description="Unique identifier for the account")
    kind: AccountKind = Field(description="Account kind (checking, savings)")
    currency: str = Field(description="Account currency (e.g., USD, EUR)")
    iban: str = Field(description="International Bank Account Number")
    routing_no: str = Field(description="Routing number or bank code")
    tail_digits: str = Field(description="Last digits of the account number")
    opened_on: str = Field(description="Account opening date (ISO-8601)")
    status: AccountStatus = Field(description="Account status (open, frozen, closed)")


class BankCard(BaseModel):
    """Represents a payment card associated with a client"""

    card_ref: str = Field(description="Unique identifier for the card")
    issuer: str = Field(description="Issuer or provider of the card")
    network: CardNetwork = Field(description="Card network (visa, mastercard)")
    tail_digits: str = Field(description="Last digits of the card")
    expiry: str = Field(description="Card expiry date (MM/YY or ISO-8601)")


class Client(BaseModel):
    """Represents a banking client with accounts, cards, beneficiaries, loans and transactions"""

    client_ref: str = Field(description="Unique identifier for the client")
    identity: ClientIdentity = Field(description="Client identity details")
    contact: ClientContact = Field(description="Client contact information")
    accounts: Dict[str, BankAccount] = Field(
        description="Dictionary of client accounts indexed by account_ref"
    )
    cards: Dict[str, BankCard] = Field(
        description="Dictionary of client cards indexed by card_ref"
    )
    authorized_beneficiaries: List[str] = Field(
        description="List of beneficiary references authorized by the client"
    )
    loan_refs: List[str] = Field(
        description="List of loan references associated with the client"
    )
    transaction_log: List[str] = Field(
        description="List of transaction references associated with the client"
    )


class TransactionCounterparty(BaseModel):
    """Represents a counterparty involved in a transaction"""

    name: str = Field(description="Counterparty name")
    account_no: str = Field(description="Counterparty account number")
    bank_code: str = Field(description="Counterparty bank code or routing number")
    swift_bic: str = Field(description="Counterparty SWIFT/BIC code")


class TransactionLineItem(BaseModel):
    """Represents a categorized line item within a transaction"""

    label: str = Field(description="Display label for the line item")
    category: str = Field(description="Spending category (e.g., groceries, utilities, fee)")
    amount: float = Field(description="Amount for this line item")
    currency: str = Field(description="Currency of the line item")
    note: str = Field(description="Additional note for the line item")


class TransactionFee(BaseModel):
    """Represents a fee applied to a transaction"""

    kind: str = Field(description="Type of fee")
    amount: float = Field(description="Fee amount")
    currency: str = Field(description="Currency of the fee")


class TransactionApproval(BaseModel):
    """Represents an approval record for a transaction"""

    method: Literal["otp", "biometric"] = Field(description="Approval method (otp, biometric)")
    approved_by: str = Field(description="Identifier of the approving party or system")
    timestamp: str = Field(description="Timestamp of approval (ISO-8601)")


class Transaction(BaseModel):
    """Represents a banking transaction"""

    txn_ref: str = Field(description="Unique identifier for the transaction")
    client_ref: str = Field(description="Reference to the client who initiated the transaction")
    account_ref: str = Field(description="Reference to the account involved")
    kind: TxnKind = Field(description="Transaction kind (deposit, withdrawal, transfer, bill_pay, card_payment)")
    direction: TxnDirection = Field(description="Transaction direction (debit, credit)")
    amount: float = Field(description="Transaction amount")
    currency: str = Field(description="Transaction currency")
    initiated_at: str = Field(description="Initiation timestamp (ISO-8601)")
    posted_at: str = Field(description="Posting timestamp (ISO-8601)")
    channel: TxnChannel = Field(description="Channel used (branch, mobile, web, atm)")
    counterparty: TransactionCounterparty = Field(description="Counterparty details")
    related_loan_ref: Optional[str] = Field(
        description="Related loan reference if applicable", default=None
    )
    status: TxnStatus = Field(description="Transaction status (pending, posted, reversed, failed)")
    line_items: List[TransactionLineItem] = Field(
        description="Itemized breakdown of the transaction"
    )
    fees: List[TransactionFee] = Field(description="Fees applied to the transaction")
    approvals: List[TransactionApproval] = Field(description="Approval events for the transaction")


class LoanRate(BaseModel):
    """Represents loan rate configuration"""

    type: RateType = Field(description="Rate type (fixed, variable)")
    apr: float = Field(description="Annual Percentage Rate")
    index: Optional[str] = Field(description="Rate index (for variable rates)", default=None)
    margin: Optional[float] = Field(description="Rate margin (for variable rates)", default=None)


class LoanCollateral(BaseModel):
    """Represents collateral associated with a loan"""

    asset_id: str = Field(description="Identifier of the collateral asset")
    description: str = Field(description="Description of the collateral")
    estimated_value: float = Field(description="Estimated value of the collateral")


class RepaymentScheduleEntry(BaseModel):
    """Represents a scheduled installment for a loan"""

    installment_no: int = Field(description="Installment sequence number")
    due_date: str = Field(description="Scheduled due date (ISO-8601)")
    amount_principal: float = Field(description="Principal component of the installment")
    amount_interest: float = Field(description="Interest component of the installment")
    total_due: float = Field(description="Total amount due for the installment")
    paid: bool = Field(description="Whether the installment has been paid")
    payment_txn_ref: Optional[str] = Field(
        description="Reference to payment transaction if paid", default=None
    )


class LoanDocument(BaseModel):
    """Represents a document associated with a loan"""

    doc_type: str = Field(description="Document type")
    uri: str = Field(description="Document URI or storage location")
    hash: str = Field(description="Integrity hash of the document")


class LoanDisbursement(BaseModel):
    """Represents the disbursement details of a loan"""

    date: str = Field(description="Disbursement date (ISO-8601)")
    to_account_ref: str = Field(description="Account reference receiving disbursement")
    txn_ref: str = Field(description="Transaction reference of the disbursement")


class LoanCharge(BaseModel):
    """Represents a charge assessed on a loan"""

    kind: LoanChargeKind = Field(description="Charge kind (origination_fee, late_fee, prepayment_penalty)")
    amount: float = Field(description="Charge amount")
    currency: str = Field(description="Charge currency")
    assessed_on: str = Field(description="Assessment date (ISO-8601)")
    txn_ref: Optional[str] = Field(description="Associated transaction reference", default=None)


class LoanRecord(BaseModel):
    """Represents a loan with terms, schedule, documents and charges"""

    loan_ref: str = Field(description="Unique identifier for the loan")
    client_ref: str = Field(description="Reference to the owning client")
    product: LoanProduct = Field(description="Loan product (personal, auto, mortgage, credit_line)")
    principal: float = Field(description="Original principal amount")
    currency: str = Field(description="Loan currency")
    term_months: int = Field(description="Loan term in months")
    rate: LoanRate = Field(description="Rate configuration for the loan")
    origination_date: str = Field(description="Origination date (ISO-8601)")
    maturity_date: str = Field(description="Maturity date (ISO-8601)")
    state: LoanState = Field(description="Loan state (active, delinquent, paid_off, charged_off)")
    collateral: Optional[LoanCollateral] = Field(
        description="Collateral backing the loan, if any", default=None
    )
    repayment_schedule: List[RepaymentScheduleEntry] = Field(
        description="Repayment schedule entries for the loan"
    )
    escrow_account_ref: Optional[str] = Field(
        description="Reference to associated escrow account, if any", default=None
    )
    documents: List[LoanDocument] = Field(description="Associated loan documents")
    disbursement: LoanDisbursement = Field(description="Disbursement details")
    charges: List[LoanCharge] = Field(description="Charges assessed on the loan")


class BeneficiaryIdentity(BaseModel):
    """Identity details for a beneficiary"""

    type: BeneficiaryType = Field(description="Beneficiary type (person, business)")
    given: Optional[str] = Field(description="Given name if person", default=None)
    family: Optional[str] = Field(description="Family name if person", default=None)
    organization: Optional[str] = Field(description="Organization name if business", default=None)


class BeneficiaryAccount(BaseModel):
    """Receiving account details for a beneficiary"""

    bank_name: str = Field(description="Bank name of the beneficiary")
    iban: str = Field(description="IBAN of the beneficiary account")
    swift_bic: str = Field(description="SWIFT/BIC of the beneficiary bank")
    routing_no: str = Field(description="Routing number or bank code")
    account_no: str = Field(description="Beneficiary account number")


class BeneficiaryRecurring(BaseModel):
    """Recurring payment configuration for a beneficiary"""

    enabled: bool = Field(description="Whether recurring payments are enabled")
    frequency: Optional[RecurringFrequency] = Field(
        description="Frequency of recurring payments (weekly, monthly)", default=None
    )
    next_date: Optional[str] = Field(
        description="Next scheduled payment date (ISO-8601)", default=None
    )


class BeneficiaryLimits(BaseModel):
    """Transfer limits for a beneficiary"""

    per_transaction: float = Field(description="Per-transaction limit")
    daily: float = Field(description="Daily limit")
    monthly: float = Field(description="Monthly limit")
    currency: str = Field(description="Currency for the limits")


class BeneficiaryVerification(BaseModel):
    """Verification status for a beneficiary"""

    status: VerificationStatus = Field(description="Verification status (pending, verified, failed)")
    verified_at: Optional[str] = Field(description="Verification timestamp (ISO-8601)", default=None)
    method: Optional[VerificationMethod] = Field(
        description="Verification method (micro_deposits, document, open_banking)", default=None
    )


class Beneficiary(BaseModel):
    """Represents an authorized beneficiary for transfers"""

    beneficiary_ref: str = Field(description="Unique identifier for the beneficiary")
    owner_client_ref: str = Field(description="Reference to the owning client")
    identity: BeneficiaryIdentity = Field(description="Beneficiary identity details")
    account: BeneficiaryAccount = Field(description="Beneficiary receiving account")
    address: MailingAddress = Field(description="Beneficiary address")
    purpose: BeneficiaryPurpose = Field(
        description="Purpose of transfers to this beneficiary (payroll, rent, family_support, vendor)"
    )
    recurring: BeneficiaryRecurring = Field(
        description="Recurring payment configuration for this beneficiary"
    )
    limits: BeneficiaryLimits = Field(description="Transfer limits for this beneficiary")
    verification: BeneficiaryVerification = Field(
        description="Verification details for this beneficiary"
    )
    notes: str = Field(description="Additional notes about the beneficiary")


class BankDB(DB):
    """Database containing bank-related data including clients, transactions, loans, and beneficiaries"""

    clients: Dict[str, Client] = Field(
        description="Dictionary of clients indexed by client_ref"
    )
    transactions: Dict[str, Transaction] = Field(
        description="Dictionary of transactions indexed by txn_ref"
    )
    loans: Dict[str, LoanRecord] = Field(
        description="Dictionary of loans indexed by loan_ref"
    )
    beneficiaries: Dict[str, Beneficiary] = Field(
        description="Dictionary of beneficiaries indexed by beneficiary_ref"
    )

    def get_statistics(self) -> Dict[str, Any]:
        """Get high-level statistics of the bank database."""
        num_clients = len(self.clients)
        num_transactions = len(self.transactions)
        num_loans = len(self.loans)
        num_beneficiaries = len(self.beneficiaries)
        total_accounts = sum(len(client.accounts) for client in self.clients.values())
        total_cards = sum(len(client.cards) for client in self.clients.values())
        return {
            "num_clients": num_clients,
            "num_transactions": num_transactions,
            "num_loans": num_loans,
            "num_beneficiaries": num_beneficiaries,
            "total_accounts": total_accounts,
            "total_cards": total_cards,
        }
```