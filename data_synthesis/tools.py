```python
"""Toolkit for the bank domain."""
from typing import List, Dict, Optional, Tuple
import json
from datetime import datetime, timezone, date

from tau2.environment.toolkit import ToolKitBase, ToolType, is_tool
from tau2.domains.bank.data_model import (
    Account,
    AccountBalance,
    BankAddress,
    BankDB,
    Beneficiary,
    BeneficiaryName,
    BankDetails,
    BeneficiaryVerification,
    TransferLimits,
    VerificationMethod,
    VerificationStatus,
    BeneficiaryStatus,
    Transaction,
    TransactionType,
    TransactionDirection,
    TransactionMethod,
    TransactionStatus,
    TransactionFee,
    TransactionHold,
    MerchantInfo,
    ExchangeInfo,
    Loan,
    LoanPaymentScheduleEntry,
    LoanRepaymentHistoryEntry,
    Client,
    Card,
)


class BankTools(ToolKitBase):
    """Frequently-used tools for the bank domain."""

    db: BankDB

    def __init__(self, db: BankDB) -> None:
        super().__init__(db)

    # -----------------------
    # Internal helper methods
    # -----------------------
    def _get_client(self, client_id: str) -> Client:
        """Get a client from the database."""
        if client_id not in self.db.clients:
            raise ValueError("Client not found")
        return self.db.clients[client_id]

    def _get_account(self, client_id: str, account_id: str) -> Account:
        """Get an account that belongs to a client."""
        client = self._get_client(client_id)
        if account_id not in client.accounts:
            raise ValueError("Account not found for client")
        return client.accounts[account_id]

    def _get_card(self, client_id: str, card_id: str) -> Card:
        """Get a card that belongs to a client."""
        client = self._get_client(client_id)
        if card_id not in client.cards:
            raise ValueError("Card not found for client")
        return client.cards[card_id]

    def _get_loan(self, client_id: str, loan_id: str) -> Loan:
        """Get a loan that belongs to a client."""
        client = self._get_client(client_id)
        if loan_id not in client.loan_ids:
            raise ValueError("Loan not found for client")
        if loan_id not in self.db.loans:
            raise ValueError("Loan not found in records")
        return self.db.loans[loan_id]

    def _get_beneficiary(self, client_id: str, beneficiary_id: str) -> Beneficiary:
        """Get a beneficiary that belongs to a client."""
        if beneficiary_id not in self.db.beneficiaries:
            raise ValueError("Beneficiary not found")
        ben = self.db.beneficiaries[beneficiary_id]
        if ben.client_id != client_id:
            raise ValueError("Beneficiary does not belong to the client")
        return ben

    def _now_iso(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _today_str(self) -> str:
        return date.today().isoformat()

    def _generate_transaction_id(self) -> str:
        next_num = len(self.db.transactions) + 1
        return f"TX-{next_num:05d}"

    def _ensure_account_active(self, account: Account) -> None:
        if account.status != "active":
            raise ValueError("Account is not active")

    def _ensure_card_active(self, card: Card) -> None:
        if card.status != "active":
            raise ValueError("Card is not active")

    def _post_transaction(
        self,
        client_id: str,
        account: Account,
        tx_type: TransactionType,
        direction: TransactionDirection,
        amount: float,
        currency: str,
        method: TransactionMethod,
        description: Optional[str] = None,
        related_transaction_id: Optional[str] = None,
        status: TransactionStatus = "posted",
    ) -> Transaction:
        """Create and store a transaction, update account balance_after field accordingly."""
        tx_id = self._generate_transaction_id()

        # Update account balances
        if direction == "debit":
            account.balance.current = round(account.balance.current - amount, 2)
            account.balance.available = round(account.balance.available - amount, 2)
        else:
            account.balance.current = round(account.balance.current + amount, 2)
            account.balance.available = round(account.balance.available + amount, 2)

        tx = Transaction(
            transaction_id=tx_id,
            client_id=client_id,
            account_id=account.account_id,
            timestamp=self._now_iso(),
            type=tx_type,
            direction=direction,
            amount=round(amount, 2),
            currency=currency,
            description=description,
            method=method,
            status=status,
            merchant=None,
            related_transaction_id=related_transaction_id,
            exchange=None,
            fees=[],
            hold=None,
            balance_after=account.balance.current,
        )
        self.db.transactions[tx_id] = tx
        return tx

    def _sum_today_transfers_for_beneficiary(
        self, from_account_id: str, beneficiary_id: str
    ) -> float:
        """Sum posted/pending transfers from an account to a beneficiary today."""
        total = 0.0
        today = self._today_str()
        needle = f"beneficiary:{beneficiary_id}"
        for tx in self.db.transactions.values():
            if (
                tx.account_id == from_account_id
                and tx.type == "transfer"
                and tx.timestamp.startswith(today)
                and tx.description
                and needle in tx.description
            ):
                total += tx.amount if tx.direction == "debit" else -tx.amount
        return round(total, 2)

    def _get_outstanding_principal(self, loan: Loan) -> float:
        paid_principal = sum(e.principal_component for e in loan.repayment_history)
        return max(0.0, round(loan.principal - paid_principal, 2))

    # -------------
    # Generic tools
    # -------------
    @is_tool(ToolType.GENERIC)
    def calculate(self, expression: str) -> str:
        """
        Calculate the result of a mathematical expression.

        Args:
            expression: The mathematical expression to calculate, such as '2 + 2'.
                        The expression can contain numbers, operators (+, -, *, /), parentheses, and spaces.

        Returns:
            The result of the mathematical expression (rounded to 2 decimals).

        Raises:
            ValueError: If the expression is invalid or contains invalid characters.
        """
        if not all(char in "0123456789+-*/(). " for char in expression):
            raise ValueError("Invalid characters in expression")
        return str(round(float(eval(expression, {"__builtins__": None}, {})), 2))

    @is_tool(ToolType.GENERIC)
    def transfer_to_human_agents(self, summary: str) -> str:
        """
        Transfer the user to a human agent, with a summary of the user's issue.
        Only transfer if
         - the user explicitly asks for a human agent, or
         - given the policy and the available tools, you cannot solve the user's issue.

        Args:
            summary: A concise summary of the user's issue.

        Returns:
            A message indicating the user has been transferred to a human agent.
        """
        return "Transfer successful"

    # ----------
    # Read tools
    # ----------
    @is_tool(ToolType.READ)
    def get_client_details(self, client_id: str) -> Client:
        """Get the details of a client."""
        return self._get_client(client_id)

    @is_tool(ToolType.READ)
    def get_account_details(self, client_id: str, account_id: str) -> Account:
        """Get the details of an account belonging to a client."""
        return self._get_account(client_id, account_id)

    @is_tool(ToolType.READ)
    def get_card_details(self, client_id: str, card_id: str) -> Card:
        """Get the details of a card belonging to a client."""
        return self._get_card(client_id, card_id)

    @is_tool(ToolType.READ)
    def get_loan_details(self, client_id: str, loan_id: str) -> Loan:
        """Get the details of a loan belonging to a client."""
        return self._get_loan(client_id, loan_id)

    @is_tool(ToolType.READ)
    def get_beneficiary_details(self, client_id: str, beneficiary_id: str) -> Beneficiary:
        """Get the details of a beneficiary belonging to a client."""
        return self._get_beneficiary(client_id, beneficiary_id)

    @is_tool(ToolType.READ)
    def get_transaction_details(self, transaction_id: str) -> Transaction:
        """Get details of a transaction by ID."""
        if transaction_id not in self.db.transactions:
            raise ValueError("Transaction not found")
        return self.db.transactions[transaction_id]

    @is_tool(ToolType.READ)
    def list_all_clients(self) -> str:
        """List client display names to client_ids as JSON sorted by name."""
        mapping: Dict[str, str] = {
            f"{c.name.first_name} {c.name.last_name}": cid
            for cid, c in self.db.clients.items()
        }
        return json.dumps(mapping, sort_keys=True)

    @is_tool(ToolType.READ)
    def find_client_id_by_email(self, email: str) -> str:
        """Find client_id by contact email."""
        for cid, c in self.db.clients.items():
            if c.contact.email.lower() == email.lower():
                return cid
        raise ValueError("Client not found")

    @is_tool(ToolType.READ)
    def find_client_id_by_name_zip(self, first_name: str, last_name: str, postal_code: str) -> str:
        """Find client_id by name and postal code (ZIP)."""
        for cid, c in self.db.clients.items():
            if (
                c.name.first_name.lower() == first_name.lower()
                and c.name.last_name.lower() == last_name.lower()
                and c.address.zip == postal_code
            ):
                return cid
        raise ValueError("Client not found")

    @is_tool(ToolType.READ)
    def list_accounts_for_client(self, client_id: str) -> str:
        """List accounts for a client as JSON {account_id: {type, currency, status, current, available}}."""
        client = self._get_client(client_id)
        result: Dict[str, Dict[str, str]] = {}
        for acc_id, acc in client.accounts.items():
            result[acc_id] = {
                "type": acc.type,
                "currency": acc.currency,
                "status": acc.status,
                "current": f"{acc.balance.current:.2f}",
                "available": f"{acc.balance.available:.2f}",
            }
        return json.dumps(result, sort_keys=True)

    @is_tool(ToolType.READ)
    def list_cards_for_client(self, client_id: str) -> str:
        """List cards for a client as JSON {card_id: {type, status, brand, last_four, exp}}."""
        client = self._get_client(client_id)
        result: Dict[str, Dict[str, str]] = {}
        for card_id, card in client.cards.items():
            result[card_id] = {
                "type": card.type,
                "status": card.status,
                "brand": card.extra_info.brand,
                "last_four": card.extra_info.last_four,
                "exp": f"{card.extra_info.exp_month}/{card.extra_info.exp_year}",
            }
        return json.dumps(result, sort_keys=True)

    @is_tool(ToolType.READ)
    def list_beneficiaries_for_client(self, client_id: str) -> str:
        """List beneficiaries for a client as JSON {beneficiary_id: {name, status, verification}}."""
        result: Dict[str, Dict[str, str]] = {}
        for bid, ben in self.db.beneficiaries.items():
            if ben.client_id == client_id:
                display = ben.name.display_name or ben.name.business_name or f"{(ben.name.first_name or '').strip()} {(ben.name.last_name or '').strip()}".strip()
                result[bid] = {
                    "name": display,
                    "status": ben.status,
                    "verification": ben.verification.status,
                }
        if not result:
            return "{}"
        return json.dumps(result, sort_keys=True)

    @is_tool(ToolType.READ)
    def list_transactions_for_account(
        self,
        account_id: str,
        start_date_iso: Optional[str] = None,
        end_date_iso: Optional[str] = None,
        status: Optional[TransactionStatus] = None,
    ) -> List[Transaction]:
        """List transactions for an account, optionally filtered by date range and status.

        Args:
            account_id: Account ID to list transactions for.
            start_date_iso: Inclusive ISO date/time lower bound (prefix match on timestamp).
            end_date_iso: Inclusive ISO date/time upper bound (prefix match on timestamp).
            status: Optional filter by transaction status.

        Returns:
            List[Transaction]: Matching transactions sorted by timestamp ascending.
        """
        txs = [
            tx for tx in self.db.transactions.values()
            if tx.account_id == account_id
        ]
        if start_date_iso:
            txs = [tx for tx in txs if tx.timestamp >= start_date_iso]
        if end_date_iso:
            txs = [tx for tx in txs if tx.timestamp <= end_date_iso]
        if status:
            txs = [tx for tx in txs if tx.status == status]
        txs.sort(key=lambda t: t.timestamp)
        return txs

    # -----------
    # Write tools
    # -----------
    @is_tool(ToolType.WRITE)
    def transfer_between_own_accounts(
        self,
        client_id: str,
        from_account_id: str,
        to_account_id: str,
        amount: float,
        memo: Optional[str] = None,
    ) -> Tuple[Transaction, Transaction]:
        """Transfer funds between two accounts owned by the same client.
        The agent must explain the transfer and ask for explicit user confirmation (yes/no) to proceed.

        Constraints:
        - Both accounts must be 'active', same currency, and belong to the client.
        - Amount must be positive and less than or equal to available balance of the source account.

        Args:
            client_id: Client ID.
            from_account_id: Source account ID.
            to_account_id: Destination account ID.
            amount: Amount to transfer.
            memo: Optional memo/description.

        Returns:
            (debit_tx, credit_tx): The created debit (source) and credit (destination) transactions.

        Raises:
            ValueError: On invalid accounts, statuses, currency mismatch, or insufficient funds.
        """
        if amount <= 0:
            raise ValueError("Amount must be positive")

        from_acc = self._get_account(client_id, from_account_id)
        to_acc = self._get_account(client_id, to_account_id)

        self._ensure_account_active(from_acc)
        self._ensure_account_active(to_acc)

        if from_acc.currency != to_acc.currency:
            raise ValueError("Currency mismatch between accounts")

        if from_acc.balance.available < amount:
            raise ValueError("Insufficient available balance in the source account")

        desc = memo or f"Internal transfer from {from_account_id} to {to_account_id}"

        debit_tx = self._post_transaction(
            client_id=client_id,
            account=from_acc,
            tx_type="transfer",
            direction="debit",
            amount=amount,
            currency=from_acc.currency,
            method="Internal",
            description=desc,
        )
        credit_tx = self._post_transaction(
            client_id=client_id,
            account=to_acc,
            tx_type="transfer",
            direction="credit",
            amount=amount,
            currency=to_acc.currency,
            method="Internal",
            description=desc,
            related_transaction_id=debit_tx.transaction_id,
        )
        # Cross-link
        self.db.transactions[debit_tx.transaction_id].related_transaction_id = credit_tx.transaction_id

        return debit_tx, credit_tx

    @is_tool(ToolType.WRITE)
    def transfer_to_beneficiary(
        self,
        client_id: str,
        from_account_id: str,
        beneficiary_id: str,
        amount: float,
        method: TransactionMethod = "ACH",
        memo: Optional[str] = None,
    ) -> Transaction:
        """Transfer funds from a client's account to an external beneficiary.
        The agent must explain the transfer and ask for explicit user confirmation (yes/no) to proceed.

        Constraints:
        - Source account must be 'active' and belong to the client.
        - Beneficiary must belong to the client, be 'active' and 'verified'.
        - Source account must be allowed for this beneficiary.
        - Per-transfer and daily limits must be respected.
        - Amount must be positive and <= available balance.

        Args:
            client_id: Client ID.
            from_account_id: Source account ID.
            beneficiary_id: Beneficiary ID (external).
            amount: Amount to transfer.
            method: Transfer method ('ACH' or 'Wire').
            memo: Optional memo.

        Returns:
            Transaction: The created debit transaction from the source account.

        Raises:
            ValueError: On invalid statuses, limits, or insufficient funds.
        """
        if amount <= 0:
            raise ValueError("Amount must be positive")

        from_acc = self._get_account(client_id, from_account_id)
        self._ensure_account_active(from_acc)

        ben = self._get_beneficiary(client_id, beneficiary_id)
        if ben.status != "active":
            raise ValueError("Beneficiary is not active")
        if ben.verification.status != "verified":
            raise ValueError("Beneficiary is not verified")
        if from_account_id not in ben.allowed_from_account_ids:
            raise ValueError("This account is not authorized for transfers to the beneficiary")

        # Limits
        if amount > ben.transfer_limits.per_transfer_limit:
            raise ValueError("Amount exceeds per-transfer limit for this beneficiary")

        today_used = self._sum_today_transfers_for_beneficiary(from_account_id, beneficiary_id)
        if today_used + amount > ben.transfer_limits.daily_limit:
            raise ValueError("Daily transfer limit exceeded for this beneficiary")

        if from_acc.balance.available < amount:
            raise ValueError("Insufficient available balance in the source account")

        desc = memo or f"Transfer to beneficiary:{beneficiary_id}"
        desc = f"{desc} beneficiary:{beneficiary_id}"

        tx = self._post_transaction(
            client_id=client_id,
            account=from_acc,
            tx_type="transfer",
            direction="debit",
            amount=amount,
            currency=from_acc.currency,
            method=method,
            description=desc,
        )
        return tx

    @is_tool(ToolType.WRITE)
    def freeze_account(self, client_id: str, account_id: str, reason: str) -> Account:
        """Freeze an account. The agent must explain the effect and ask for explicit user confirmation (yes/no) to proceed.

        Notes:
        - Frozen accounts cannot perform new debits until unfrozen.

        Args:
            client_id: Client ID.
            account_id: Account ID to freeze.
            reason: Reason for freezing (for audit/logging).

        Returns:
            Account: The account after status update.

        Raises:
            ValueError: If account is already frozen or closed.
        """
        acc = self._get_account(client_id, account_id)
        if acc.status == "closed":
            raise ValueError("Cannot freeze a closed account")
        if acc.status == "frozen":
            raise ValueError("Account is already frozen")
        acc.status = "frozen"
        return acc

    @is_tool(ToolType.WRITE)
    def unfreeze_account(self, client_id: str, account_id: str, reason: str) -> Account:
        """Unfreeze an account. The agent must explain the effect and ask for explicit user confirmation (yes/no) to proceed.

        Args:
            client_id: Client ID.
            account_id: Account ID to unfreeze.
            reason: Reason for unfreezing (for audit/logging).

        Returns:
            Account: The account after status update.

        Raises:
            ValueError: If account is not frozen or is closed.
        """
        acc = self._get_account(client_id, account_id)
        if acc.status == "closed":
            raise ValueError("Cannot unfreeze a closed account")
        if acc.status != "frozen":
            raise ValueError("Account is not frozen")
        acc.status = "active"
        return acc

    @is_tool(ToolType.WRITE)
    def block_card(self, client_id: str, card_id: str, reason: str) -> Card:
        """Block a card. The agent must explain the effect and ask for explicit user confirmation (yes/no) to proceed.

        Args:
            client_id: Client ID.
            card_id: Card ID to block.
            reason: Reason for blocking.

        Returns:
            Card: The card after status update.

        Raises:
            ValueError: If card is already blocked or expired.
        """
        card = self._get_card(client_id, card_id)
        if card.status == "blocked":
            raise ValueError("Card is already blocked")
        if card.status == "expired":
            raise ValueError("Card is expired")
        card.status = "blocked"
        return card

    @is_tool(ToolType.WRITE)
    def unblock_card(self, client_id: str, card_id: str, reason: str) -> Card:
        """Unblock a card. The agent must explain the effect and ask for explicit user confirmation (yes/no) to proceed.

        Args:
            client_id: Client ID.
            card_id: Card ID to unblock.
            reason: Reason for unblocking.

        Returns:
            Card: The card after status update.

        Raises:
            ValueError: If card is not blocked or is expired.
        """
        card = self._get_card(client_id, card_id)
        if card.status == "expired":
            raise ValueError("Card is expired")
        if card.status != "blocked":
            raise ValueError("Card is not blocked")
        card.status = "active"
        return card

    @is_tool(ToolType.WRITE)
    def set_card_pin(self, client_id: str, card_id: str) -> Card:
        """Mark a card PIN as set (no PIN value stored here). The agent must explain and ask for explicit user confirmation (yes/no) to proceed.

        Args:
            client_id: Client ID.
            card_id: Card ID.

        Returns:
            Card: The card after updating pin_set.

        Raises:
            ValueError: If card is blocked or expired.
        """
        card = self._get_card(client_id, card_id)
        if card.status != "active":
            raise ValueError("PIN can only be set when card is active")
        card.pin_set = True
        return card

    @is_tool(ToolType.WRITE)
    def verify_beneficiary(
        self,
        client_id: str,
        beneficiary_id: str,
        method: VerificationMethod = "instant",
    ) -> Beneficiary:
        """Verify a beneficiary. The agent must explain and ask for explicit user confirmation (yes/no) to proceed.

        Args:
            client_id: Client ID.
            beneficiary_id: Beneficiary ID.
            method: Verification method.

        Returns:
            Beneficiary: The beneficiary after verification.

        Raises:
            ValueError: If beneficiary not found or already verified/failed.
        """
        ben = self._get_beneficiary(client_id, beneficiary_id)
        if ben.verification.status == "verified":
            raise ValueError("Beneficiary is already verified")
        ben.verification.status = "verified"
        ben.verification.method = method
        ben.verification.verified_at = self._now_iso()
        ben.status = "active"
        return ben

    @is_tool(ToolType.WRITE)
    def update_beneficiary_limits(
        self,
        client_id: str,
        beneficiary_id: str,
        per_transfer_limit: float,
        daily_limit: float,
    ) -> Beneficiary:
        """Update beneficiary transfer limits. The agent must explain and ask for explicit user confirmation (yes/no) to proceed.

        Args:
            client_id: Client ID.
            beneficiary_id: Beneficiary ID.
            per_transfer_limit: New per-transfer limit.
            daily_limit: New daily limit.

        Returns:
            Beneficiary: The beneficiary after limits update.

        Raises:
            ValueError: If limits are non-positive.
        """
        if per_transfer_limit <= 0 or daily_limit <= 0:
            raise ValueError("Limits must be positive")
        ben = self._get_beneficiary(client_id, beneficiary_id)
        ben.transfer_limits.per_transfer_limit = round(per_transfer_limit, 2)
        ben.transfer_limits.daily_limit = round(daily_limit, 2)
        return ben

    @is_tool(ToolType.WRITE)
    def make_loan_payment(
        self,
        client_id: str,
        loan_id: str,
        from_account_id: str,
        amount: float,
        method: TransactionMethod = "Internal",
        memo: Optional[str] = None,
    ) -> Tuple[Transaction, LoanRepaymentHistoryEntry]:
        """Make a payment toward a loan using a client's account.
        The agent must explain the payment and ask for explicit user confirmation (yes/no) to proceed.

        Constraints:
        - Loan must belong to the client and be 'active'.
        - From account must belong to the client and be 'active'.
        - From account must match the loan's linked_repayment_account_id.
        - Amount must be positive and <= available balance.

        Allocation:
        - Interest component is approximated as outstanding_principal * (APR/12).
        - Remaining amount applied to principal. Fees component is 0.00 here.

        Args:
            client_id: Client ID.
            loan_id: Loan ID.
            from_account_id: Account ID to debit for the payment.
            amount: Payment amount.
            method: Payment method (e.g., 'Internal' or 'ACH').
            memo: Optional memo.

        Returns:
            (transaction, repayment_entry): The created debit transaction and loan repayment history entry.

        Raises:
            ValueError: On invalid statuses, mismatched account, or insufficient funds.
        """
        if amount <= 0:
            raise ValueError("Amount must be positive")

        loan = self._get_loan(client_id, loan_id)
        if loan.status != "active":
            raise ValueError("Loan is not in active status")

        from_acc = self._get_account(client_id, from_account_id)
        self._ensure_account_active(from_acc)

        if loan.linked_repayment_account_id != from_account_id:
            raise ValueError("From account does not match the loan's linked repayment account")

        if from_acc.balance.available < amount:
            raise ValueError("Insufficient available balance in the source account")

        outstanding = self._get_outstanding_principal(loan)
        monthly_rate = loan.interest_rate_apr / 12.0
        interest_due = round(outstanding * monthly_rate, 2)
        interest_component = min(amount, interest_due)
        principal_component = round(max(0.0, amount - interest_component), 2)
        fees_component = 0.0

        desc = memo or f"Loan payment for {loan_id}"
        tx = self._post_transaction(
            client_id=client_id,
            account=from_acc,
            tx_type="payment",
            direction="debit",
            amount=amount,
            currency=loan.currency,
            method=method,
            description=desc,
        )

        repay_entry = LoanRepaymentHistoryEntry(
            transaction_id=tx.transaction_id,
            posted_at=tx.timestamp,
            amount=round(amount, 2),
            currency=loan.currency,
            method=method,
            principal_component=principal_component,
            interest_component=interest_component,
            fees_component=fees_component,
        )
        loan.repayment_history.append(repay_entry)

        # Mark a due schedule entry as paid if amount >= the earliest due entry
        due_entries = [e for e in loan.payment_schedule if e.status == "due"]
        if due_entries:
            due_entries.sort(key=lambda e: e.due_date)
            earliest = due_entries[0]
            if amount >= earliest.amount:
                earliest.status = "paid"
                earliest.transaction_id = tx.transaction_id

        return tx, repay_entry

    @is_tool(ToolType.WRITE)
    def add_beneficiary_basic(
        self,
        client_id: str,
        beneficiary_id: str,
        display_name: str,
        bank_name: str,
        account_number_masked: str,
        routing_number: Optional[str],
        iban: Optional[str],
        swift_bic: Optional[str],
        address1: str,
        address2: str,
        city: str,
        state: str,
        zip_code: str,
        country: str,
        allowed_from_account_ids: List[str],
        per_transfer_limit: float,
        daily_limit: float,
        notes: Optional[str] = None,
    ) -> Beneficiary:
        """Add a basic beneficiary record for a client. The agent must explain and ask for explicit user confirmation (yes/no) to proceed.

        Notes:
        - This creates the beneficiary in 'active' but 'pending' verification status.
        - Use verify_beneficiary to mark as verified before transfers.

        Args:
            client_id: Client ID.
            beneficiary_id: Unique beneficiary ID to assign.
            display_name: Display name for beneficiary.
            bank_name: Beneficiary bank name.
            account_number_masked: Masked account identifier.
            routing_number: Domestic routing number (if applicable).
            iban: IBAN (if applicable).
            swift_bic: SWIFT/BIC code (if applicable).
            address1: Address line 1.
            address2: Address line 2.
            city: City.
            state: State/Province.
            zip_code: Postal/ZIP code.
            country: Country.
            allowed_from_account_ids: Account IDs allowed to transfer to this beneficiary.
            per_transfer_limit: Per-transfer limit.
            daily_limit: Daily limit.
            notes: Optional notes.

        Returns:
            Beneficiary: The created beneficiary.

        Raises:
            ValueError: If beneficiary ID already exists, invalid limits, or client not found.
        """
        self._get_client(client_id)  # validate existence

        if beneficiary_id in self.db.beneficiaries:
            raise ValueError("Beneficiary ID already exists")

        if per_transfer_limit <= 0 or daily_limit <= 0:
            raise ValueError("Limits must be positive")

        ben = Beneficiary(
            beneficiary_id=beneficiary_id,
            client_id=client_id,
            name=BeneficiaryName(display_name=display_name),
            type="individual",
            bank_details=BankDetails(
                bank_name=bank_name,
                account_number_masked=account_number_masked,
                routing_number=routing_number,
                iban=iban,
                swift_bic=swift_bic,
            ),
            address=BankAddress(
                address1=address1,
                address2=address2,
                city=city,
                state=state,
                zip=zip_code,
                country=country,
            ),
            allowed_from_account_ids=allowed_from_account_ids,
            transfer_limits=TransferLimits(
                per_transfer_limit=round(per_transfer_limit, 2),
                daily_limit=round(daily_limit, 2),
            ),
            verification=BeneficiaryVerification(
                status="pending",
                method="document",
                verified_at=None,
            ),
            status="active",
            created_at=self._now_iso(),
            notes=notes,
        )
        self.db.beneficiaries[beneficiary_id] = ben
        client = self._get_client(client_id)
        client.beneficiary_ids.append(beneficiary_id)
        return ben
```