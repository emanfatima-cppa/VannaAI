"""app/training/it_pop_data.py – Q&A pairs and documentation for POP instance."""

IT_POP_TRAINING: dict = {
    "documentation": [
        # ── Core Domain Overview & Hierarchy ──────────────────────────────────
        """
        POP (Purchase of Power) manages Independent Power Producer
        (IPP / Vendor) data, Power Purchase Agreements (PPAs), and invoice processing lifecycle
        for power generation in CPPA.

        Data Hierarchy & Granularity:
          Plant ➔ Site ➔ Fuel ➔ Invoice Type ➔ Blocks ➔ Components

        Domain Filtering Scope & Extraction Rules:
        - Strict Column-Existence Filtering Principle: Apply default domain filters ONLY IF the corresponding column exists in the queried table. If the column is present, the filter MUST be applied. If the column is absent from the target table, omit that filter:
        - Fuel Type Filter: Extract ONLY standalone Coal fuel type (FUEL_TYPE = 'Coal') whenever target table contains FUEL_TYPE column. Do NOT include hybrid fuel types like Coal and Bagasse in any case.
        - Invoice Category Filter: Extract ONLY Monthly and Hourly invoices (INV_CATEGORY IN ('Monthly', 'Hourly')) whenever target table contains INV_CATEGORY column. If absent, omit this filter.
        - Invoice Type Filter: Extract ONLY EPP invoices (INV_TYPE = 'EPP' or INVOICE_TYPE = 'EPP') whenever target table contains INV_TYPE or INVOICE_TYPE. If absent, omit this filter.
        - Invoice Sub-Type Filter: Extract ONLY EPP invoices (INV_SUB_TYPE = 'EPP') whenever target table contains INV_SUB_TYPE. If absent, omit this filter. Apply both filters when both columns are present.
        - Approval Status Filter: Apply (UPPER(APPROVAL_STATUS) LIKE '%APPROV%' OR APPROVAL_STATUS = 'Approved' OR UPPER(APPROVAL_STATUS) LIKE '%INCOMPLETE%' OR APPROVAL_STATUS = 'Incomplete') filter BY DEFAULT ONLY when querying the PPA table (CPPA_POP_PPA_DATA_ALL_T). For the Verified table (CPPA_POP_VERIFIED_DATA_ALL_T) and Unverified/Pending table (CPPA_NOT_VERIFIED_ALERT_T), filter by status ONLY if the user explicitly asks for a specific status.
        - Hourly Data & Approval Hierarchy Join Rule: Whenever querying for any hourly data (using CPPA_POP_INV_HOURLY_DATA_T) or approval workflow / invoice hierarchy (using CPPA_POP_APPROVAL_HISTORY_T), ALWAYS JOIN the target table with CPPA_POP_VERIFIED_DATA_ALL_T on the INV_HEADER_ID column and apply standard verified domain filters on CPPA_POP_VERIFIED_DATA_ALL_T: FUEL_TYPE = 'Coal', INV_CATEGORY IN ('Monthly', 'Hourly'), INV_TYPE = 'EPP', and INV_SUB_TYPE = 'EPP'. In approval history queries (CPPA_POP_APPROVAL_HISTORY_T), whenever the user mentions a user name or employee name, filter on RECIPIENT_ROLE (e.g. (UPPER(h.RECIPIENT_ROLE) LIKE '%<NAME>%' OR LOWER(h.RECIPIENT_ROLE) LIKE '%<name>%')).
        - Deduplication & Multi-Row Aggregation Handling: Tables in POP often contain multiple rows per invoice where invoice-level, header-level, or general column attributes/amounts are repeated across duplicate rows for the same invoice or entity. Whenever querying, listing, or summing repeated header/invoice-level values (e.g., total verified value of a period, invoice, or entity), ensure duplicate values per invoice are NOT repeatedly summed across duplicate rows. Always apply SELECT DISTINCT, subquery deduplication, or appropriate grouping so that values for the same invoice/entity are counted or displayed only once. When listing limited records (e.g. 'list 5 invoices'), ensure SELECT DISTINCT is applied so that exactly N distinct/unique entities are returned (e.g. SELECT DISTINCT ... FETCH FIRST n ROWS ONLY).
        - Component Inclusion Filter (INC_IN_TOT): When a user asks a generic question (e.g., generic total verified, verified, claimed values, or component totals in general), apply ONLY the YES flag filter (INC_IN_TOT = 'YES'). However, whenever an EXACT specific component name is mentioned in the query (e.g., 'FCC Amount', 'VO&M Amount', 'Fuel Price', 'NEO (kWh)', or any specific component name), do NOT apply any INC_IN_TOT filter — include and show both 'YES' and 'NO' rows for that component (omit the INC_IN_TOT filter).
        - Component Name Selection & Priority: When asked for a component name or when an overall question involves a component name, check STANDARD_COMP_NAME (or STANDARD_COMPONENT_NAME) first. If the component name mentioned by the user matches a value in STANDARD_COMP_NAME, filter using STANDARD_COMP_NAME. If the component name does NOT match STANDARD_COMP_NAME, fall back to matching and filtering on COMP_NAME. In target tables containing STANDARD_COMP_NAME (e.g., CPPA_POP_VERIFIED_DATA_ALL_T), prefer SELECTing STANDARD_COMP_NAME (or fallback to COMP_NAME).
        - Invoice Due Date Priority: When asked for the due date of an invoice (e.g., "give me the due date of this invoice"), ALWAYS prioritize REVISED_FINAL_DUE_DATE if available; if it is NULL, fall back to FINAL_DUE_DATE (using NVL(REVISED_FINAL_DUE_DATE, FINAL_DUE_DATE) or COALESCE(REVISED_FINAL_DUE_DATE, FINAL_DUE_DATE) AS DUE_DATE). NEVER use DEFAULT_DUE_DATE.
        - Delay / Late Approved / Late Verified Invoices vs Due for Payment Rules:
          1) Delay / Late Approved / Verified Late Invoices (Synonyms: 'delay invoices', 'delayed invoices', 'approved late invoices', 'late approved invoices', 'approved after due date', 'invoices approved after due date', 'which invoices are approved after due date', 'delayed approval', 'approval delay', 'verified late', 'late verified', 'delayed verification', 'verification delay', 'invoices verified after due date'): ALWAYS use STRICTLY FINAL_DUE_DATE — NEVER use NVL or REVISED_FINAL_DUE_DATE for this calculation. Formula: (TRUNC(v.FINAL_DUE_DATE) - TRUNC(v.APPROVAL_DATE_FIN)) AS DELAY_DAYS. Negative (-ve) = delayed; Positive (+ve) = on time. WHERE filter: v.FINAL_DUE_DATE IS NOT NULL AND v.APPROVAL_DATE_FIN IS NOT NULL.
          2) Invoices Due for Payment / Overdue Payment / Unpaid Invoices (e.g. 'due for payment', 'overdue payment', 'unpaid invoices'): Calculate outstanding payment balance ONLY as: (v.TOTAL_VERIFIED_VALUE - NVL(v.AP_PAYMENT_VALUE, 0)) AS OUTSTANDING_PAYMENT_AMOUNT. WHERE: (v.AP_PAYMENT_VALUE IS NULL OR v.AP_PAYMENT_VALUE < v.TOTAL_VERIFIED_VALUE). Do NOT use NVL(REVISED_FINAL_DUE_DATE, FINAL_DUE_DATE) or any date condition for this type of query.\n"
        - Date / Billing Month Year Expansion: Whenever the user enters a date or billing month with a 2-digit year (e.g., 'Jan-24', 'Jan 24', 'May 26'), ALWAYS expand the 2-digit year to a full 4-digit YYYY format (e.g. 'JAN-2024') in SQL filtering conditions (e.g., UPPER(BILLING_MONTH) = 'JAN-2024' OR BILLING_MONTH = 'JAN-24' OR BILLING_MONTH = 'Jan-24').
        - Invoice Number Filtering (INVOICE_NO / IPP_INV_NO / DIARY_NO): Categorical columns (FUEL_TYPE, INV_CATEGORY) use exact equality =. However, for free-text search / user runtime inputs like invoice numbers (INVOICE_NO, IPP_INV_NO, DIARY_NO), IPP names, and officer names, ALWAYS use LIKE with wildcards % and dual UPPER/LOWER case matching (e.g., (UPPER(INVOICE_NO) LIKE '%2015/01551%' OR LOWER(INVOICE_NO) LIKE '%2015/01551%')). Never use exact = equality for invoice numbers.
        """,

        # ── IPP Name Abbreviations ──────────────────────────────────────────
        """
        Use full IPP name when generating SQL. Users typically type short names or abbreviations. 
        Map these short names to their full IPP names before querying:
          CPHGCL        → China Power Hub Generation Company (Pvt.) Ltd
          EPTL          → Engro Powergen Thar (Pvt) Limited
          HSREL         → Huaneng Shandong Ruyi Energy (Pvt) Ltd
          LPGCL         → Lakhra Power Generation Company Limited-(Genco-4)
          PQEPC         → Port Qasim Electric Power Company (Pvt.) Limited
          LEPCL         → Lucky Electric Power Company Limited
          TNPTL         → ThalNova Power Thar (Pvt.) Ltd
          TCB1 or TCB-1 → Thar Coal Block-1 Power Generation Company (Pvt) Limited
          TEL           → Thar Energy Limited
        Note: Use the exact full name in SQL filters (e.g., IPP_NAME = 'Engro Powergen Thar (Pvt) Limited').
        """,

        # ── Energy Payment (EPP) Invoice Component Naming Conventions ───────
        """
        Component mapping and naming conventions for Energy Payment (EPP) invoices (NON-EXHAUSTIVE):
        Users may use short forms, full names, or alternate naming conventions when asking questions.
        This table provides a mapping guide for common synonyms/aliases to standard DB component names:

        DB Component Short Name  │ Naming Conventions / Full Names
        ─────────────────────────┼──────────────────────────────────────────────────────────
        K.H Amount               │ plac / heat rate correction factor / Kl / Kh
        D.H Amount               │ annual heat rate degradation / heat rate degradation / DH
        NEO [kWh]                │ verified neo / verified generation / verified energy / verified kWh / NEO
        Available Capacity (KW)  │ verified capacity / verified available capacity / available capacity
        FCC Amount               │ fuel cost / Rs / kWh / FCC
        Ash Disposal Amount      │ Ash Disposal / ash disposal rate
        Lime stone Amount        │ Lime stone / lime stone rate
        VO&ML Amount             │ VOM / variable payment / variable O&M / VO&ML Rate
        Fixed FCC Amount         │ fixed payment / fixed variable payment / fixed variable cost / Fixed FCC rate
        pwf                      │ period weighing factor

        CRITICAL NON-RESTRICTION RULE: This list is a non-exhaustive guide for synonym mapping. DO NOT restrict component queries to only these 10 components. Users can ask for ANY component present in the database. For ANY component requested by the user, ALWAYS filter and match on STANDARD_COMP_NAME first; if no match is found, fall back to matching on COMP_NAME.
        """,

        # ── Table: CPPA_POP_PPA_DATA_ALL_T ─────────────────────────────────── 
        """
        CPPA_POP_PPA_DATA_ALL_T — Master Table for Power Purchase Agreements (PPA).
        This table contains comprehensive master data for Power Purchase Agreements (PPA) agreed between CPPA and Independent Power Producers (IPPs). 
        Extract PPA data for Coal fuel type (FUEL_TYPE = 'Coal') and EPP invoice type (INVOICE_TYPE = 'EPP'). Include records with APPROVAL_STATUS as 'Approved' or 'Incomplete' by default: (UPPER(APPROVAL_STATUS) LIKE '%APPROV%' OR APPROVAL_STATUS = 'Approved' OR UPPER(APPROVAL_STATUS) LIKE '%INCOMPLETE%' OR APPROVAL_STATUS = 'Incomplete').
        It holds contract terms, policy descriptions, capacity limits (Contracted & Dependable MW), agreement dates, effective periods, interest rate calculations, block structures, fuel types, tariff components (component names, types, zones, values, formulas, units), claim portal & diary/invoice flags, and audit metadata.

        Key columns:
        - PPA_NO                 : PPA contract / agreement number
        - IPP_NAME               : Name of the IPP vendor / power producer
        - IPP_SITE               : Vendor plant site 
        - IPP_ADDRESS            : Physical address of the IPP vendor / plant
        - POWER_POLICY           : Applicable power policy (Policy 2002, 2015, etc.) 
        - POWER_POLICY_DESC      : Applicable power policy (Policy 2002, 2015, etc.) description
        - CONTRACTED_CAPACITY    : Capacity identified in PPA at the time of agreement (MW)
        - DEPENDABLE_CAPACITY    : Actual capacity that the plant is producing / tested capacity (MW)
        - PPA_TERM               : PPA agreement life / total tenure (years)
        - AGREEMENT_DATE         : PPA agreement signing date
        - FINANCIAL_CLOSE_DATE   : Target date / time allowed for IPP to complete financial arrangements for installation
        - REQUIRED_COD           : Required Commercial Operation Date on which the plant must be operational
        - ACTUAL_COD             : Actual Commercial Operation Date when the plant became commercially functional and operational
        - PPA_EFFECTIVE_FROM     : PPA start date from which the agreement becomes functional and effective
        - PPA_EFFECTIVE_TO       : PPA end date until which the agreement remains functional and effective
        - INVOICE_TYPE           : Associated PPA invoice type
        - IS_HOURLY              : Flag indicating invoice billing frequency (If 'Y' / 'Yes' then Hourly billing; otherwise if 'N' / 'No' then Monthly billing)
        - ADVANCE_PAYMENT        : Yes/No flag indicating whether CPPA provides advance payment/capacity to IPP
        - INT_RATE_TYPE          : Method for interest rate calculation on delayed payments (e.g., KIBOR, RIFO, 1 week, 3 months as per agreement)
        - INT_CALC_FIXED_DAYS    : Fixed number of days used for interest calculation on delayed payments
        - BLOCK_NO               : Physical dependency and capacity block identifier based on plant complex configuration (e.g., Complex: entire power plant acts as a single block; Solar: Block No. per panel array like Block I, Block II; Wind: based on capacity / energy level)
        - PART_OF                : Classification and grouping hierarchy of components
        - FUEL_TYPE              : Source of energy/fuel that the plant uses to produce electricity (e.g., Coal)
        - PPA_BLOCK_EFFECTIVE_TO : PPA block deadline date / effective end date
        - COMP_TYPE              : Component type classification:
                                     * 'related': component data sourced from another form/reference (e.g. Reference Tariff, Present Rate, Avg. Exchange Rate)
                                     * 'input'  : manual input data (e.g. from PPA or Invoice)
                                     * 'formula': calculated dynamically using a formula
        - COMP_ZONE              : Source zone / origin indicating where component data comes from for related and input types (e.g., for related: 'Reference Tariff', 'Present Rate', 'Avg. Exchange Rate'; for input: 'Invoice', 'PPA')
        - COMP_NAME              : Name of the component
        - COMP_VALUE             : Respective value for the component
        - UNIT                   : Measurement unit for the component (e.g., Rs, kWh, index, factor)
        - FORMULA                : Mathematical formula used to calculate different tariff components
        - FCA_COMPONNET_NAME     : Fuel Cost Adjustment (FCA) component grouping and in which category will the component fall
        - SHOW_ON_DIARY          : Flag indicating whether the component is shown in diary / CDXP portal or not
        - SHOW_ON_INV            : Flag indicating whether the component is shown on the invoice or not
        - INCLUD_IN_CLAIM_PORTAL : Flag indicating whether the particular component will be included in the claim portal or not
        - INC_IN_TOT             : Flag indicating whether the component is included in the invoice / billing amount total or not
        - CREATION_DATE          : System creation timestamp / date when the invoice or record was created
        - CREATED_BY             : Person / user who created the record
        - IS_DISABLE             : Status flag indicating if PPA record/component is disabled
        - APPROVAL_STATUS        : Status flag indicating PPA approval status (Filter: (UPPER(APPROVAL_STATUS) LIKE '%APPROV%' OR APPROVAL_STATUS = 'Approved' OR UPPER(APPROVAL_STATUS) LIKE '%INCOMPLETE%' OR APPROVAL_STATUS = 'Incomplete'))
        """,

        # ── Table: CPPA_NOT_VERIFIED_ALERT_T ────────────────────────────────
        """
        CPPA_NOT_VERIFIED_ALERT_T — Table for Unverified / Pending / Incomplete & Rejected Invoices.
        This table contains information about all invoices that are not fully verified yet, including rejected, pending, inprocess, and incomplete invoices.
        ALWAYS query from this table whenever the user asks about:
        - Rejected Invoices (e.g. "rejected invoices", "invoices rejected", "how many invoices were rejected", "Invoice Reject")
        - Pending / Inprocess / Incomplete Invoices (e.g. "pending invoices", "inprocess invoices", "incomplete invoices", "unverified items", "pending days", "on desk")
        - Workflow statuses ('Diary Approved', 'Diary Incomplete', 'Invoice Inprocess', 'Invoice Incomplete', 'Invoice', 'Invoice Reject').
        Extract and query ONLY for Coal fuel IPPs (ALWAYS join CPPA_NOT_VERIFIED_ALERT_T with CPPA_POP_PPA_DATA_ALL_T on UPPER(n.IPP_NAME) = UPPER(p.IPP_NAME) to filter and select ONLY Coal fuel type IPPs where p.FUEL_TYPE = 'Coal') and EPP invoices (INV_TYPE = 'EPP'). Note: This table does NOT contain INV_CATEGORY column, so omit INV_CATEGORY filtering completely.

        Synonyms for unverified/pending/rejected invoices: rejected invoice, invoices rejected, invoice reject, not verified, unverified alert, pending invoice, inprocess invoice, incomplete invoice

        Key columns:
        - IPP_NAME               : Name of the IPP / Vendor
        - IPP_SITE               : IPP plant site 
        - INV_TYPE               : Type of invoice submitted
        - DIARY_NO               : Diary tracking number 
        - INVOICE_NO             : Invoice number that comes from ERP
        - REC_INV_AMOUNT         : Total received invoice amount
        - RECEIVING_DATE         : Date invoice was received
        - INV_DUE_DATE           : Due date provided by IPP for invoice payment
        - PENDING_DAYS           : Number of days remaining until the due date.
        - APPROVAL_STATUS        : Workflow approval status of the invoice. Possible values: 'Diary Approved', 'Diary Incomplete', 'Invoice Inprocess', 'Invoice Incomplete', 'Invoice', 'Invoice Reject'. For rejected invoices, filter: (UPPER(APPROVAL_STATUS) LIKE '%REJECT%' OR APPROVAL_STATUS = 'Invoice Reject').
        - ON_DESK                : Name of the officer / personnel currently holding the invoice file on their desk (e.g., 'Mr. Asfandyar Shakeel', 'Hamdan Wazir')
        - INITIATOR / INITIATOR_EMAIL : Name and email of the person who is creating invoice.
        - MANAGER_NAME / MANAGER_EMAIL : Finance manager name and email who is verifying invoices
        - DGM_NAME / DGM_EMAIL   : Name and email of Deputy General Manager overseeing approval
        - FORM_NAME              : Workflow / approval form type indicating whether the record is related to 'Diary' or 'Invoice'
        - EVENT_STATUS           : Workflow stage / current processing status of the invoice (e.g., 'Invoice Send To Finance', 'Invoice Send to Tech Department', 'Invoice Received', 'Invoice Accepted By Finance')
        - LAST_UPDATE_DATE       : Invoice last update date
        """,

        # ── Table: CPPA_POP_VERIFIED_DATA_ALL_T ─────────────────────────────
        """
        CPPA_POP_VERIFIED_DATA_ALL_T — Table for Fully Verified & Approved Invoices.
        Primary and default table to query whenever asking about verified invoices in general, top invoices, total verified values, approved invoice totals, or complete verified invoice details. 
        Extract ONLY data for Coal fuel type (FUEL_TYPE = 'Coal'), EPP invoice type and sub-type (INV_TYPE = 'EPP' and INV_SUB_TYPE = 'EPP'), and Monthly & Hourly FORM/INVOICE.
        Contains comprehensive information regarding verified invoices at all hierarchy levels (Plant ➔ Site ➔ Fuel ➔ Invoice Type ➔ Block ➔ Component level). Includes standard invoice components stored in LEV_COMP (e.g., 'VO&M Rate', 'FCC Rate', 'Fuel Price', 'Dependable Capacity (MW)', 'VO&M Amount', 'FCC Amount', 'NEO (kWh)', etc.).
        CRITICAL TABLE SELECTION RULE: This table contains ONLY approved/verified invoices. NEVER query this table for rejected invoices, pending invoices, or unverified workflow statuses! Whenever asked about rejected or pending invoices, ALWAYS query CPPA_NOT_VERIFIED_ALERT_T instead.

        Synonyms for verified invoices: invoice, invoices, top invoices, verified invoice, approved invoice, verified amount, billing details

        Key columns:
        - INV_HEADER_ID          : Unique invoice header identifier used to join with CPPA_POP_INV_HOURLY_DATA_T and CPPA_POP_APPROVAL_HISTORY_T
        - IPP_NAME               : Name of the IPP vendor / power producer
        - IPP_SITE               : Vendor plant site name
        - IS_HISTORICAL          : Indicator showing if invoice is historical ('Y' - before ERP) or non-historical (after ERP)
        - IPP_EMAIL / IPP_ADDRESS: IPP email and physical address details
        - POWER_POLICY / POWER_POLICY_DESC : Power policy name and description
        - INV_TYPE / INV_SUB_TYPE: Invoice type and its sub-type
        - INV_CATEGORY           : Invoice category ('Monthly' or 'Hourly')
        - ADVANCE_PAYMENT        : Yes/No flag indicating whether CPPA provides advance payment/capacity to IPP
        - FUEL_TYPE              : Source of energy/fuel that the plant uses to produce electricity (e.g., Coal)
        - BLOCK_NO               : Physical dependency and capacity block identifier based on plant complex configuration (e.g., Complex: entire power plant acts as a single block; Solar: Block No per panel array like Block I, Block II; Wind: based on capacity / energy level)
        - COMP_TYPE              : Component type classification:
                                     * 'related': component data sourced from another form/reference (e.g. Reference Tariff, Present Rate, Avg. Exchange Rate)
                                     * 'input'  : manual input data (e.g. from PPA or Invoice)
                                     * 'formula': calculated dynamically using a formula
        - COMP_ZONE              : Source zone / origin indicating where component data comes from for related and input types (e.g., for related: 'Reference Tariff', 'Present Rate', 'Avg. Exchange Rate'; for input: 'Invoice', 'PPA')
        - COMP_NAME              : Component name in invoice/portal
        - STANDARD_COMP_NAME     : Standardized component name. ALWAYS use and filter on STANDARD_COMP_NAME instead of COMP_NAME (e.g., "VO&M Amount", "FCC Amount", "Fuel Price", "NEO (kWh)", etc.) whenever querying or filtering component names, because COMP_NAME contains raw variant values (e.g., "Amount (for VO&M)", "Variable O&M Amount").
        - COMP_VALUE             : Value for the component
        - COMP_UNIT              : Measurement unit for the component (e.g., Rs, kWh, index, factor)
        - FCA_COMPONNET_NAME     : Fuel Cost Adjustment (FCA) component grouping and category classification
        - DIARY_NO               : Internal CPPA diary tracking number
        - IPP_INV_NO             : Invoice number coming from CDXP
        - INV_RECEIVED_DATE      : Date when invoice was received (from CDXP)
        - GL_DATE_CL             : Accounting claim date for invoice claim (contains date, month, and year, e.g., 31-OCT-17)
        - GL_PERIOD_CL           : Claim accounting period in month-year format (e.g., OCT-17, recording expense in the month claimed)
        - INV_PERIOD_FRM         : Invoice effective start date (billing period from date)
        - INV_PERIOD_TO           : Invoice effective end date (billing period to date)
        - GL_DATE_VR             : Invoice verification accounting date (contains date, month, and year, e.g., 31-OCT-17)
        - GL_PERIOD_VR           : Invoice verification accounting period in month-year format (e.g., OCT-17)
        - BILLING_MONTH          : Billing month (e.g., MAY-2026) representing the billing cycle/consumption period for which the bill is generated
        - TRANSFER_TO_AP         : Indicator if verified invoice has been transferred to Accounts Payable (AP)
        - TOTAL_CLAIMED_VALUE    : Total invoice amount claimed by IPP (energy consumption, fuel costs, or other expenses)
        - TOTAL_VERIFIED_VALUE   : Main column for Total Verified Value / Approved Invoice Amount verified by CPPA
        - TOTAL_DIFFERENCE_VALUE : Difference between total claimed value and verified value (when CPPA verifies a different/lower amount)
        - BLK_CLAIMED_VALUE      : Block-wise amount claimed by IPP
        - BLK_CPPA_WORKING_VALUE : Block-wise amount calculated by CPPA
        - BLK_VERIFIED_VALUE     : Block-wise verified value (if BLK_CLAIMED_VALUE < BLK_CPPA_WORKING_VALUE then BLK_CLAIMED_VALUE, otherwise BLK_CPPA_WORKING_VALUE)
        - ADV_ALREADY_PAID_CL    : Advance payment amount claimed by IPP indicating how much advance payment has already been made (applicable when ADVANCE_PAYMENT = 'Yes')
        - INVOICE_NO             : Unique identifier for the invoice (FROM ERP)
        - ADV_ALREADY_PAID_CPPA  : Advance payment amount calculated / worked out by CPPA indicating how much advance payment has already been made (applicable when ADVANCE_PAYMENT = 'Yes')
        - CLAIMED_VALUE          : Component-level rate, value, or amount claimed by IPP
        - CPPA_WORKING           : Component-level value calculated by CPPA
        - VERIFIED_VALUE         : Component-level verified value (CPPA working value, or claimed value if claim is lower)
        - DIFF_VALUE_VF          : Difference between component claimed value and CPPA working value
        - INC_IN_TOT             : Flag indicating whether this component is included/added in the invoice total calculation
        - SHOW_ON_DIARY          : Flag indicating whether the component is shown in diary / CDXP portal or not
        - SHOW_ON_INV            : Flag indicating whether the component is shown on the invoice or not
        - AP_INVOICE_VALUE       : Accounts Payable (AP) invoice entry amount / total verified value transferred to AP
        - AP_PAYMENT_VALUE       : Actual total payment amount paid to vendor via AP
        - DIFF_CAUSE             : Cause / reason category for the differential invoice category
        - DIFF_CAUSE_DESC        : Detailed description and explanation of the difference cause for differential invoice category
        - CREATED_BY             : Person / user who created the invoice after diary entry
        - CREATION_DATE          : Timestamp / date when the invoice was created
        - LAST_UPDATED_BY        : Invoice last updated by whom
        - LAST_UPDATE_DATE       : Invoice last update date
        - AP_LAST_UPDATE_DATE    : Timestamp / date of the last action performed in Accounts Payable (AP) after the invoice is verified in POP and transferred to AP
        - PRE_POST               : Differential categorization indicator ('Pre': differential invoice type for invoices prior to ERP implementation; 'Post': differential invoice type for invoices after ERP implementation)
        - PARENT_INV_NO          : Parent invoice reference number. Used when original invoices (e.g., Invoices A, B, C for Jan, Feb, Mar) have NOT been paid yet and NEPRA revises/changes the tariff rate; any new revised/differential invoice created will reference those original unpaid invoices as its parent invoices.
        - MAIN_INV_NO            : Invoice number for miscellaneous invoice category / debit notes
        - MAIN_INV_TOTAL_AMOUNT  : Total amount of miscellaneous invoice / debit note
        - DUE_DATE_TO_BE_CALCULATED_FROM : Base reference date written on the invoice for invoice payment calculation
        - DUE_DATE_TERM          : Number of days allowed for invoice payment (e.g., 25 days)
        - DEFAULT_DUE_DATE       : Default due date calculated as DUE_DATE_TO_BE_CALCULATED_FROM + DUE_DATE_TERM days. DO NOT use this column when asked for invoice due date.
        - DUE_DATE_TOLERANCE     : Holiday / weekend adjustment days (+1 day if due date falls on Sunday to shift to Monday; -2 days if on weekend to shift to Friday)
        - FINAL_DUE_DATE         : Final payment due date for invoice (fallback if REVISED_FINAL_DUE_DATE is NULL)
        - REVISED_FINAL_DUE_DATE : Most revised / updated final due date for invoice payment. When the user asks for   invoice due date, always prioritize REVISED_FINAL_DUE_DATE and fall back to FINAL_DUE_DATE (using NVL(REVISED_FINAL_DUE_DATE, FINAL_DUE_DATE) or COALESCE(REVISED_FINAL_DUE_DATE, FINAL_DUE_DATE) AS DUE_DATE). NEVER use DEFAULT_DUE_DATE.
        - APPROVAL_STATUS        : Status flag indicating invoice approval status in verified table (Contains ONLY 'Approved' records. Filter: (UPPER(APPROVAL_STATUS) LIKE '%APPROV%' OR APPROVAL_STATUS = 'Approved'))
        - CANCELLATION_DATE      : Date of cancellation of diary     
        - CANCELLATION_STATUS    : Status flag indicating cancellation status of invoice
        - CANCELLATION_GL_DATE   : Cancellation date of invoice
        - LETTER_MAIL_CHECK      : Yes/No flag indicating whether the invoice is approved and the verification letter is emailed to the IPP
        - DEBIT_NOTE_CATEGORY    : Category classification for debit notes (contains only miscellaneous invoice category and adjustments)
        - REF_INVOICE_NO / REF_INVOICE_NUMBER : Reference invoice number. Used when an invoice (e.g., Invoice A) is already PAID, and subsequently a new differential/adjustment invoice (e.g., Invoice B) is generated due to tariff/rate changes by NEPRA; Invoice A is referenced in Invoice B.
        - REF_BILLING_MONTH      : Billing month of the referenced paid invoice (e.g., MAY-2026) indicating the original service/consumption period of the reference invoice.
        - DISPUTE_CATEGORY       : Dispute type or category for invoice disputes
        - REMARKS                : Remarks made/given by Finance on the invoice
        - DISPUTE_NATURE         : Responsible department for the dispute (e.g., 'Finance', 'Technical', or both 'Finance/Technical')
        - DISPUTE_REMARKS        : Remarks explaining why the dispute occurred / dispute rationale details
        - REMARKS_TECHNICAL      : Additional / technical remarks on the invoice
        - INITIATOR_REMARKS_TECH : Remarks given on the invoice by the Technical department initiator
        - INITIATOR_REMARKS      : Remarks given on the invoice by the initiator (user who created the invoice)
        - APPROVAL_DATE_TECH     : final approval date by technical department
        - APPROVAL_DATE_FIN      : final approval date of invoice or by finance department
        """,

        # ── Table: CPPA_POP_APPROVAL_HISTORY_T ─────────────────────────────
        """
        CPPA_POP_APPROVAL_HISTORY_T — Approval History Table for POP Invoices.
        This table contains the approval workflow and hierarchy details for invoices.
        JOIN RULE: When user asks for approval workflow or hierarchy of invoices, query CPPA_POP_APPROVAL_HISTORY_T JOINED with CPPA_POP_VERIFIED_DATA_ALL_T on the INV_HEADER_ID column, and apply standard verified domain filters on CPPA_POP_VERIFIED_DATA_ALL_T: FUEL_TYPE = 'Coal', INV_CATEGORY IN ('Monthly', 'Hourly'), INV_TYPE = 'EPP', and INV_SUB_TYPE = 'EPP'.

        Key columns:
        - INV_HEADER_ID          : Foreign key linking to CPPA_POP_VERIFIED_DATA_ALL_T.INV_HEADER_ID
        - VENDOR_NAME            : Name of the IPP vendor / power producer
        - VENDOR_SITE_CODE       : Vendor plant site code / location
        - DOCUMENT_NO            : Document number representing the invoice number
        - BILLING_MONTH          : Billing month (e.g., MAY-2026) representing the billing cycle/consumption period for which the bill is generated
        - INV_PERIOD_FRM         : Invoice effective start date (billing period from date)
        - INV_PERIOD_TO          : Invoice effective end date (billing period to date)
        - GL_DATE                : General Ledger / Accounting date for invoice claim/verification
        - RECIPIENT_ROLE         : Employee Name / User Name. Name of the person/employee who responded, or the pending recipient required to respond if the notification is still open (if End Date is null). Whenever the user mentions a user name or employee name in approval history queries, ALWAYS filter on RECIPIENT_ROLE (e.g. UPPER(RECIPIENT_ROLE) LIKE '%<NAME>%' or LOWER(RECIPIENT_ROLE) LIKE '%<name>%').
        - USER_DEP               : Department of the recipient / user holding the notification
        - USER_JOB               : Position / job designation of the recipient user
        - BEGIN_DATE             : Timestamp / date when the notification arrived
        - END_DATE               : Timestamp / date when the notification ended / completed
        - INV_TYPE               : Type of invoice submitted (e.g., EPP)
        - APPROVAL_STATUS        : Overall approval status of the invoice (e.g., 'Cancelled', 'Incomplete', 'Inprocess', 'Approved')
        - FORM_NAME              : Workflow / approval form type indicating whether the record is related to 'Diary' or 'Invoice'
        - TOT_EXC_GST_CL         : Total invoice claim value by IPP
        - TOT_EXC_GST            : Total invoice value verified by CPPA
        - DIFF_EXC_GST           : Difference between total claimed value (TOT_EXC_GST_CL) and CPPA verified value (TOT_EXC_GST)
        - APPROVAL_STATUS_TECH   : Approval status for invoices sent to the Technical department (Possible values: 'Approved', 'Cancelled',’Inprocess’, '(null)')
        - INVOICE_CREATION_DATE  : Timestamp / date when the invoice was created
        """,

        # ── Table: CPPA_POP_INV_HOURLY_DATA_T ──────────────────────────────
        """
        CPPA_POP_INV_HOURLY_DATA_T — Hourly Invoice Data Table for Purchase of Power (POP).
        This table contains hourly invoice details generated for invoices on an hourly basis.
        JOIN RULE: When user asks for any type of hourly data, query CPPA_POP_INV_HOURLY_DATA_T JOINED with CPPA_POP_VERIFIED_DATA_ALL_T on the INV_HEADER_ID column, and apply standard verified domain filters on CPPA_POP_VERIFIED_DATA_ALL_T: FUEL_TYPE = 'Coal', INV_CATEGORY IN ('Monthly', 'Hourly'), INV_TYPE = 'EPP', and INV_SUB_TYPE = 'EPP'.

        Key columns:
        - INV_HEADER_ID          : Foreign key linking to CPPA_POP_VERIFIED_DATA_ALL_T.INV_HEADER_ID
        - INVOICE_NO             : Unique identifier for the invoice (FROM ERP)
        - DIARY_NO               : Internal CPPA diary tracking number 
        - INV_TYPE               : Type of invoice submitted (e.g., EPP)
        - BLK_COMPLEX            : Physical dependency and capacity block identifier based on plant complex configuration (e.g., Complex: entire power plant acts as a single block; Solar: Block No per panel array like Block I, Block II; Wind: based on capacity / energy level)
        - BILLING_MONTH          : Billing month (e.g., MAY-2026) representing the billing cycle/consumption period for which the bill is generated
        - INV_PERIOD_FRM         : Invoice effective start date (billing period from date)
        - INV_PERIOD_TO          : Invoice effective end date (billing period to date)
        - APPROVAL_STATUS        : Workflow approval status of the invoice
        - FUEL_TYPE              : Source of energy/fuel that the plant uses to produce electricity (e.g., Coal)
        - COL_ENTITY_LABLE       : Component name (simple component name or prefixed format like 'Company: Component Name', e.g., 'CPPA: Principal Amount')
        - DATE_COL               : Date for which the hourly data is recorded
        - HOUR_NO                : Hour number representing the specific hour of the day (e.g., 1 for 1st hour, 4 for 4th hour up to 24)
        - COMP_VALUE             : Value for the component
        """,
    ],
    "qa_pairs": [
        {
            "question": "list all ipps",
            "sql": "SELECT DISTINCT p.IPP_NAME, p.IPP_SITE, p.POWER_POLICY, p.CONTRACTED_CAPACITY, p.DEPENDABLE_CAPACITY, p.FUEL_TYPE FROM CPPA_POP_PPA_DATA_ALL_T p WHERE (UPPER(p.FUEL_TYPE) = 'COAL' OR p.FUEL_TYPE = 'Coal') AND (UPPER(p.INVOICE_TYPE) = 'EPP' OR p.INVOICE_TYPE = 'EPP') AND (UPPER(p.APPROVAL_STATUS) LIKE '%APPROV%' OR p.APPROVAL_STATUS = 'Approved' OR UPPER(p.APPROVAL_STATUS) LIKE '%INCOMPLETE%' OR p.APPROVAL_STATUS = 'Incomplete') ORDER BY p.IPP_NAME;"
        },
        {
            "question": "GIVE ME NOT VERIFIED INVOICES",
            "sql": "SELECT DISTINCT n.DIARY_NO, n.INVOICE_NO, n.IPP_NAME, n.IPP_SITE, n.INV_TYPE, n.APPROVAL_STATUS, n.REC_INV_AMOUNT, n.RECEIVING_DATE, n.INV_DUE_DATE, n.PENDING_DAYS, n.ON_DESK, n.EVENT_STATUS, n.LAST_UPDATE_DATE FROM CPPA_NOT_VERIFIED_ALERT_T n JOIN CPPA_POP_PPA_DATA_ALL_T p ON UPPER(n.IPP_NAME) = UPPER(p.IPP_NAME) WHERE p.FUEL_TYPE = 'Coal' AND (UPPER(p.APPROVAL_STATUS) LIKE '%APPROV%' OR p.APPROVAL_STATUS = 'Approved' OR UPPER(p.APPROVAL_STATUS) LIKE '%INCOMPLETE%' OR p.APPROVAL_STATUS = 'Incomplete') AND (UPPER(n.INV_TYPE) = 'EPP' OR n.INV_TYPE = 'EPP') FETCH FIRST 100 ROWS ONLY;"
        },
    ],
}