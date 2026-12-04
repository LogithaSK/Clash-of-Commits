# AuraRupee – AI & Rule Engine Specifications
**Owner:** Logitha (AI Track)
**Purpose:** Defines the deterministic logic for Insights, Quests, and FlexiFi mode multipliers. 
**Constraint:** All outputs must be pure Python dictionaries. No LLM calls, no DB calls. The backend (Kavi Nisha) consumes these dictionaries.

---

## 1. The Core Novelty: Adaptive Financial Quest Engine
Unlike standard gamified apps that give fixed points for opening the app, AuraRupee adapts difficulty based on the user's **FlexiFi Mode** and **Budget Status**.

### 1.1 FlexiFi Mode Multipliers (Adaptive Difficulty)
When a user switches modes, the "Boss" and "Rewards" scale automatically.
*   **Lock:** Highest discipline. Bosses have more HP, but reward the most tokens.
*   **Balanced:** Default. Moderate HP and rewards.
*   **Flex:** Easier bosses, fewer tokens.
*   **Hardcore Flex:** Easiest bosses, lowest tokens.

### 1.2 Spend Boss Triggers (Contextual Quests)
A Spend Boss is ONLY generated when a specific spending threshold is breached. 
*   **Rule:** If `transaction.category` matches a boss AND `transaction.amount` > (Category Budget * 0.8), generate a quest.
*   **Boss Mapping:**
    *   `Food` -> **Hunger Monster** (Base HP: 100)
    *   `Transport` -> **Fuel Phantom** (Base HP: 80)
    *   `Shopping` -> **Impulse Dragon** (Base HP: 120)
    *   `Entertainment` -> **Distraction Demon** (Base HP: 90)

---

## 2. SpendSense Insights Engine Rules
These rules generate the alerts shown on the dashboard. They are purely deterministic based on transaction history.

*   **INS-01: 80% Budget Warning**
    *   `IF` (Total Spent This Month / Monthly Budget) >= 0.80 
    *   `THEN` Return `{"type": "budget_warning", "severity": "high", "message": "You have used 80% of your monthly budget."}`
*   **INS-02: Category Overspend**
    *   `IF` (Spent on Category / Category Budget) >= 0.90
    *   `THEN` Return `{"type": "category_limit", "severity": "medium", "message": "You are close to your {category} limit."}`
*   **INS-03: Spending Spike**
    *   `IF` (Spent on Category this week) > (Spent on Category last week * 1.5)
    *   `THEN` Return `{"type": "spike", "severity": "medium", "message": "Your {category} spending is up 50% from last week."}`

---

## 3. Non-Punitive Token Ledger Rules
**Novelty Guardrail:** Deductions are never silent. Essential expenses are protected.

### 3.1 Earning Tokens
*   **Daily Budget Followed:** +10 (End of day check: Spent < Daily Limit)
*   **Weekly Budget Completed:** +50
*   **Savings Goal Achieved:** +100
*   **Responsible Streak:** +20 (Every 7 consecutive days under budget)

### 3.2 Deductions (Reviewable)
*   **Self-Set Commitment Broken:** -10 (Requires `reviewable=True` flag in DB)
*   **Category Budget Repeatedly Exceeded:** -15 (Requires `reviewable=True` flag)

### 3.3 Essential Expense Protection (THE DIFFERENTIATOR)
*   `IF` `transaction.category` is in `ESSENTIAL_CATEGORIES` (e.g., Transport, Bills) 
*   `AND` `transaction.amount` < 500 
*   `THEN` **Bypass all penalty rules.** No negative tokens can be awarded for this transaction.

---

## 4. Contextual Financial Learning (Tie to 2021 Paper)
When an Insight is triggered, we show a micro-lesson to address the research gap (Gamification without literacy).
*   `budget_warning` -> "Rule of Thumb: The 50/30/20 rule suggests 50% for needs, 30% for wants, and 20% for savings."
*   `spike` -> "Spikes often happen on weekends. Pre-planning your weekend spend can prevent this."
*   `category_limit` -> "Categorizing your spending is the first step to controlling it."

---

## 5. Research Mapping (From the 2021 Paper)
*   **Finding:** Gamification increases engagement but not literacy.
*   **Our Implementation:** We pair every token reward with a Contextual Learning tip.
*   **Finding:** Novice users engage in higher-risk investments.
*   **Our Implementation:** FlexiFi "Lock" mode acts as a risk-mitigation tool by enforcing strict limits.