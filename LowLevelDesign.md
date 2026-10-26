# CodePop Low Level Design Document

## Introduction

<!-- TODO: Purpose of this document, what it covers, and who it is for. -->

## Backlog development plan

### Sprint breakdown

<!-- TODO: List each sprint with its priority (M/S/C), length, and goals. -->

* Sprint 1 **(M)**:
* Sprint 2 **(S)**:
* Sprint 3 **(C)**:

### Sprint Tasks Outline

#### Sprint 1

##### Front-End Team

* TODO

##### Middle-End Team

* TODO

##### Back-End Team

* TODO

#### Sprint 2

##### Front-End Team

* TODO

##### Middle-End Team

* TODO

##### Back-End Team

* TODO

#### Sprint 3

##### Front-End Team

* TODO

##### Middle-End Team

* TODO

##### Back-End Team

* TODO

### All Tasks Outline

<!-- TODO: Full task list grouped by feature, each tagged with its priority (M/S/C). -->

#### Redirects

* TODO

#### Home

* TODO

#### Sign Up / Create Account

* TODO

#### Sign In

* TODO

#### Complaints

* TODO

#### Saved Drinks / Favorites

* TODO

#### Preferences

* TODO

#### Pre-set Menu

* TODO

#### Drink Creation

* TODO

#### Randomly Generated Drinks

* TODO

#### Cart

* TODO

#### Purchase / Checkout

* TODO

#### Geolocation / Start Order Creation

* TODO

#### Confirmation

* TODO

#### Ratings

* TODO

#### Admin Dashboard

* TODO

#### Manager Dashboard

* TODO

## System architecture

<!-- TODO: Describe the overall architecture and how the front-end, middle-end, back-end, and external services interact. -->

## Subsystems and UML class diagrams

<!-- TODO: Add or update diagrams and describe each subsystem. -->

### App objects

<!-- TODO: diagram -->

## User flow

This section describes the intended journeys through CodePop, including entry points, user actions, system responses, and recovery paths. Screen details and interaction contracts are specified in [User interfaces](#user-interfaces);
### Entry, sign-up, and sign-in

* **Guest:** Open Home and begin creating an order without signing in. Guest access covers the current order; favorites, preferences, and account history are not saved.
* **New account:** Home -> account header -> Sign In -> Sign Up -> enter account details and accept the agreement -> submit -> complete email verification -> Sign In. Show the introductory tutorial for a new user and allow it to be reopened later.
* **Returning user:** Open Sign In directly or when entering a protected page -> submit credentials -> return to the intended destination, or Home if none was recorded. Retain the cart through authentication.
* **Invalid input or failed authentication:** Remain on the form, identify the problem, and allow correction or retry. Do not treat an unverified account as verified.
* **Staff:** After authentication, show only authorized dashboard entries. Check role and store/region scope on the server when opening a dashboard or submitting an action.

### Customer ordering and pickup

**Entry:** A guest or signed-in customer opens Home. **Successful outcome:** The accepted order is prepared at the selected store and the customer collects it using the pickup code.

| Step | Customer action | System response and next destination |
| :---- | :---- | :---- |
| 1. Choose a drink | Create a drink manually, select a menu/seasonal drink, generate a suggestion, or open a saved drink from Account. | Open Drink Design with a new draft or the selected recipe. Saved drinks and personalized generation require an account; guests can use general suggestions. |
| 2. Customize | Choose size, soda, ice, syrups, and add-ins; review ingredients and the estimated price. Regenerate a suggestion if desired. | Update the draft and visualization. Require a size and at least one soda before Add to Cart. |
| 3. Review the cart | Add the drink, adjust quantities, edit/remove items, or return to create another drink. | Show the updated subtotal. Editing opens the selected cart item in Drink Design; Save Changes replaces it, while Cancel preserves the original. Disable Checkout for an empty cart. |
| 4. Choose a store | Open Checkout and select a pickup store, optionally using location-based suggestions. | Allow manual store selection when location is denied or unavailable. Revalidate prices and ingredient availability for the selected store; explain changes before payment. |
| 5. Choose preparation timing | Select manual start, a scheduled pickup time, or consent to geolocation-based preparation. | Show an estimate and validate store hours and preparation capacity. Offer valid future times when immediate preparation is unavailable. |
| 6. Pay | Review subtotal, tax, final total, store, and pickup choices; submit through the supported payment controls. | Disable repeat submission and track the checkout attempt. Open Confirmation only after payment is confirmed and the order is accepted. |
| 7. Review confirmation | Read the order reference, store/address, pickup estimate, and access to pickup information. Select View Order or Close. | View Order opens Active Order / Order Details. Close returns Home with an Active Order card. Clear only cart items included in the accepted order and retain guest access to that order. |
| 8. Start and track preparation | Press Start Order when permitted, or wait for the scheduled/geolocation trigger. Reopen the order from Home or a notification. | The backend checks payment and start eligibility, then reports waiting/scheduled, in-progress, and ready states. Reopening the screen does not resubmit payment or restart preparation. |
| 9. Collect the order | Open pickup instructions and enter the order code at the selected store's cooler. | Confirm pickup through the store/backend and show the picked-up state. Show reminders and the applicable discard warning while the order remains uncollected. |
| 10. Follow up | Open completed Order Details to rate an eligible purchased drink or request support. | Validate rating eligibility before saving; support opens the order-related conversation. Signed-in customers can revisit their order history from Account. |

Preparation timing branches after successful payment:

* **Manual:** Wait for Start Order. Disable it when the store is closed or cannot finish preparation before closing; explain why and show available scheduling options.
* **Scheduled:** The backend starts preparation in time for the selected pickup time, subject to store availability.
* **Geolocation:** Start only when the backend's consent, proximity, timing, and availability conditions are met. If location becomes unavailable, explain the issue and keep manual/scheduled alternatives accessible.

### Cancellation, support, and recovery

| Situation | User flow and result |
| :---- | :---- |
| Leave before payment | Edit/remove cart items or leave Checkout. No purchase is created by navigation alone. |
| Payment fails | Stay in Checkout with cart and selections intact. Correct the problem and retry without creating duplicate purchases. |
| Payment is pending or the connection is lost | Show awaiting confirmation; recover the existing checkout attempt before permitting another purchase attempt. Do not clear the cart or start preparation while payment is unconfirmed. |
| Cancel a paid order | Active Order -> Cancel Order -> confirm intent -> server checks that preparation has not started -> cancel and initiate the automatic refund immediately. Display the returned refund status; if preparation has already begun, refresh the order and explain why cancellation is unavailable. |
| Request a complaint refund | Order Details -> support -> provide issue details -> confirm the request -> submit for human review. Show requested, approved/denied, and completed states as returned; a chatbot response is not a completed refund. Refund eligibility requires that preparation has not started. |
| Request a remake | Order Details -> support -> explain the problem -> confirm a remake at the original store -> submit an eligible request. After backend acceptance, show the linked remake order and estimate without charging again. |
| Manage favorites/preferences | Sign in -> Account -> select the relevant editor -> change values -> Save or Cancel. Save updates the account only after acceptance; failed saves retain edits for retry. |
| Session expires | Request sign-in for the protected action, then restore the intended destination. Keep private data hidden while signed out and retain the customer's cart. |

### Staff workflows

Each workflow begins with sign-in and an authorized dashboard entry. Keep the current store, region, or assigned locations visible throughout the journey. Direct links use the same access checks as dashboard navigation.

| Role and entry point | Main flow | Completion and recovery |
| :---- | :---- | :---- |
| Manager -> Manager Dashboard | Review the assigned store's revenue, inventory, orders, coolers, and machine status -> select an alert/order -> inspect details -> submit a supply request or review an eligible complaint refund. | Refresh the affected record after acceptance. Show refund processing status separately from review approval; keep failed actions retryable. Machine status changes remain a repair-staff action. |
| Admin -> Admin Dashboard | Search permitted accounts -> select an account -> review details -> edit, freeze/unfreeze, remove, or create a manager account as authorized. | Confirm destructive actions with the affected account/store identified, then refresh the record. Retain editable input after failed saves. |
| Super admin -> Super Admin Dashboard | Search stores -> select a store -> open its administrative view -> perform an authorized action -> return to the store list. Use separate entries for store/hub registration and store-key revocation. | Preserve list filters on return and clear old store data before switching context. Confirm revocation against the named store; show unavailable stores explicitly. |
| Repair staff -> Repair Schedule Dashboard | Review assigned machines/deadlines -> optionally import and validate a CSV -> select a machine -> inspect history -> update status or schedule service -> review an optimized itinerary before applying it. | Invalid imports report row/field errors and save no records. Successful changes refresh details and priorities. Warning countdowns and shutdowns reflect backend rules; failed updates are not completed repairs. |
| Logistics manager -> Supply Dashboard | Select an authorized hub/store -> inspect stock and requests -> import usage CSV -> review the seasonal forecast -> create/update a supply schedule -> preview manual routing or Auto Route -> explicitly save the proposal. | Validate permissions, stock, transfer type, and the applicable 1,000-mile delivery limit before saving. Invalid imports save no records. Revalidate stale proposals and show the accepted shipment/schedule status. |

### Role flow diagrams

These diagrams expand the workflows above for all seven roles in the requirements access table. The shared customer flow defines checkout, preparation, and pickup for both customer roles. Staff actions always recheck authorization and scope on the server; an expired session returns to Sign In, and access denial hides protected data.

#### Account user (`account_user`)

```mermaid
flowchart TD
    Entry["Open account or protected destination"] --> Login["Sign In / Sign Up and verify email"]
    Login --> Auth{"Authentication accepted?"}
    Auth -->|"No: show error and retry"| Login
    Auth -->|"Yes: restore destination and cart"| Home["Home / Account"]
    Home -->|"Favorites or preferences"| Edit["Review and edit saved values"]
    Edit -->|"Save"| Save{"Server accepts update?"}
    Save -->|"No: retain edits and show error"| Edit
    Save -->|"Yes"| Home
    Edit -->|"Cancel"| Home
    Home -->|"Create / menu / personalized suggestion / saved recipe"| Design["Review drink in Drink Design"]
    Design --> Order["Shared cart, checkout, confirmation, and pickup flow"]
    Home -->|"Active Order / order history"| Details["Authorized Order Details"]
    Order --> Details
    Details -->|"Eligible purchased drink"| Rate["Submit rating; show accepted result or retry"]
    Details -->|"Before preparation"| Cancel["Request cancellation; show cancellation/refund result"]
    Details -->|"Support"| Support["Submit eligible refund or free remake request"]
    Home -->|"Sign Out"| Exit["End session; return Home; hide private screens"]
```

#### Manager (`manager`)

```mermaid
flowchart TD
    Login["Sign In"] --> Scope{"Manager role and assigned-store access?"}
    Scope -->|"No"| Denied["Access denied; hide store data"]
    Scope -->|"Yes"| Dash["Manager Dashboard: assigned store"]
    Dash -->|"Inspect operations"| View["Revenue, inventory, orders, coolers, machine status"]
    View --> Dash
    Dash -->|"Low-stock alert"| Request["Enter supply items, quantities, and destination store"]
    Request --> Submit{"Supply request accepted?"}
    Submit -->|"No: retain input; explain failure"| Request
    Submit -->|"Yes: refresh request status"| Dash
    Dash -->|"Complaint refund request"| Review["Inspect order and issue; approve or deny"]
    Review --> Decision{"Server accepts review and confirms eligibility?"}
    Decision -->|"No: refresh eligibility / retry failed review"| Review
    Decision -->|"Accepted denial"| Result["Show review result and refresh order"]
    Decision -->|"Accepted approval"| Refund["Track payment service refund status"]
    Refund -->|"Updated status"| Result
    Result --> Dash
```

Machine conditions are view-only in this workflow; repair staff perform machine-status updates. Refund approval is shown separately from completed refund processing.

#### Admin (`admin`)

```mermaid
flowchart TD
    Login["Sign In"] --> Scope{"Admin role and assigned-store access?"}
    Scope -->|"No"| Denied["Access denied; hide protected data"]
    Scope -->|"Yes"| Dash["Admin Dashboard: assigned store"]
    Dash -->|"Store operations"| Operations["Review store metrics; use permitted manager workflows"]
    Operations --> Dash
    Dash -->|"Manage accounts"| Search["Search permitted accounts and select a record"]
    Search --> Action["Inspect / edit / freeze / unfreeze / remove"]
    Dash -->|"Create manager account"| Create["Enter new manager account details"]
    Action -->|"Submit change"| Confirm{"Destructive action?"}
    Create -->|"Submit"| Validate["Validate input, role, and account/store scope"]
    Confirm -->|"No"| Validate
    Confirm -->|"Yes"| Prompt["Identify account/store and request confirmation"]
    Prompt -->|"Confirm"| Validate
    Prompt -->|"Cancel"| Search
    Validate --> Result{"Change accepted?"}
    Result -->|"Yes: refresh record/list"| Dash
    Result -->|"Validation or request failure"| Retry["Retain editable input and allow correction/retry"]
    Retry --> Validate
    Result -->|"Permission denied"| Denied
```

Assigned-store access follows the documented admin-scope assumption; the diagram does not resolve the conflicting high-level security table.

#### Super admin (`super_admin`)

```mermaid
flowchart TD
    Login["Sign In"] --> Scope{"Super-admin access?"}
    Scope -->|"No"| Denied["Access denied; hide protected data"]
    Scope -->|"Yes"| Dash["Super Admin Dashboard"]
    Dash --> Search["Search stores across regions"]
    Search --> Select["Select store; clear previous store data"]
    Select --> Available{"Selected store available?"}
    Available -->|"No"| Unavailable["Show unavailable state and retry/back actions"]
    Unavailable --> Search
    Available -->|"Yes"| Admin["Selected-store administrative view"]
    Admin -->|"Manage store or permitted accounts"| Work["Use admin/manager workflows in selected-store context"]
    Work --> Admin
    Admin -->|"Back: preserve search and filters"| Search
    Dash -->|"Register store/hub"| Register["Enter registration details"]
    Dash -->|"Revoke store key"| Revoke["Select store/key; confirm named target"]
    Register --> Submit["Submit authorized change"]
    Revoke -->|"Confirm"| Submit
    Revoke -->|"Cancel"| Dash
    Submit --> Result{"Change accepted?"}
    Result -->|"Yes: refresh affected record"| Dash
    Result -->|"No"| Retry["Show failure; retain input for correction/retry"]
    Retry --> Submit
```

#### Repair staff (`repair_staff`)

```mermaid
flowchart TD
    Login["Sign In"] --> Scope{"Repair role and assigned-location access?"}
    Scope -->|"No"| Denied["Access denied; hide machine data"]
    Scope -->|"Yes"| Dash["Repair Schedule Dashboard: assigned stores"]
    Dash -->|"Import schedule"| File["Select maintenance CSV"]
    File --> Valid{"CSV valid?"}
    Valid -->|"No: save nothing; show row/field errors"| File
    Valid -->|"Yes"| Import["Commit import; refresh affected schedule"]
    Import -->|"Accepted"| Dash
    Import -->|"Failed: show error and retry"| File
    Dash -->|"Inspect priority / deadline"| Machine["Machine details, history, and warning countdown"]
    Machine --> Edit["Update permitted status or schedule service"]
    Edit --> Save{"Server accepts update?"}
    Save -->|"No: retain edits and explain failure"| Edit
    Save -->|"Yes: refresh details and priorities"| Dash
    Dash -->|"Optimize route"| Route["Generate itinerary across assigned repair stops"]
    Route --> Review["Review travel order and service constraints"]
    Route -->|"Generation failed: retry"| Route
    Review -->|"Cancel"| Dash
    Review -->|"Apply"| Apply{"Schedule accepted?"}
    Apply -->|"No: explain failure; revise proposal"| Review
    Apply -->|"Yes: refresh schedule"| Dash
```

Warning countdowns, service deadlines, and shutdown states come from the backend/machine rules. Reviewing or applying an itinerary does not itself mark repairs complete.

#### Logistics manager (`logistics_manager`)

```mermaid
flowchart TD
    Login["Sign In"] --> Scope{"Logistics role and region/hub access?"}
    Scope -->|"No"| Denied["Access denied; hide supply data"]
    Scope -->|"Yes"| Dash["Supply Dashboard: assigned region and managed hubs"]
    Dash -->|"Inspect stock / requests"| Inventory["Select authorized source and destination"]
    Dash -->|"Analyze usage"| File["Select supply-usage CSV"]
    File --> Valid{"CSV valid?"}
    Valid -->|"No: save nothing; show row/field errors"| File
    Valid -->|"Yes"| Import["Commit usage import"]
    Import -->|"Accepted"| Forecast["Generate and review seasonal usage forecast"]
    Import -->|"Failed: show error and retry"| File
    Forecast -->|"Generation failed: retry"| Forecast
    Forecast -->|"Create/update supply schedule"| Proposal["Draft delivery or recurring supply schedule"]
    Inventory --> Proposal
    Proposal --> Preview["Preview manual route / Auto Route proposal"]
    Preview -->|"Generation failed: retain draft and retry"| Proposal
    Preview -->|"Cancel"| Dash
    Preview -->|"Explicit Save"| Validate{"Scope, stock, transfer type, and distance valid?"}
    Validate -->|"No: show errors; revise stale proposal"| Proposal
    Validate -->|"Yes"| Save{"Shipment/schedule accepted?"}
    Save -->|"No: retain proposal; recover status or retry"| Proposal
    Save -->|"Yes"| Track["Refresh inventory and track shipment/schedule status"]
    Track --> Dash
```

Apply the 1,000-mile limit where required for eligible deliveries. Forecasting uses the specified seasonal time-series model, and a preview does not commit a route or schedule.

## User interfaces

This section expands the screens and mockups in Section 7 of [RealHighLevelDesign.md](RealHighLevelDesign.md) into page behavior, navigation, UI state, and interaction contracts. It also covers the ordering, maintenance, and supply workflows required elsewhere in that document and in [RequirementsDoc.md](RequirementsDoc.md).

The component and function names below describe the intended design; they do not imply that those interfaces already exist in the code.

### Accessibility

* Give every input a visible label, and give icon-only controls descriptive accessible names such as "Open cart" or "Remove vanilla syrup."
* Support keyboard navigation with a logical focus order and a visible focus indicator. After a page change, move focus to the page heading; after a validation failure, move it to the first invalid field.
* Explain validation errors next to their fields. Announce asynchronous results, such as a failed payment or successful save, to screen readers.
* Use text and icons alongside color for selected items, errors, machine conditions, and order status.
* Use black text and icons on the pink accent background. For the specified accent, `#F7A1FF`, white text has approximately 1.83:1 contrast and black text has approximately 11.50:1 contrast.
* Provide generous button padding and keep controls separated enough to select individually. Text enlargement must not hide controls or overlap content.
* Provide previous/next buttons for drink carousels so navigation does not require swiping.
* Support small screens and Android landscape orientation. Content must remain scrollable when the keyboard is open, and fixed navigation must not cover inputs or action buttons.
* These are design requirements; accessibility compliance must not be claimed solely from the mockups or palette.

### Shared layout and components

| Design element | Specification |
| :---- | :---- |
| Main background | White, `#FFFFFF`. |
| Card/secondary background | Light gray, `#F7F7F7`. Gray placeholder boxes in the mockups represent unfinished controls rather than final components. |
| Text and icons | Black, `#000000`. |
| Accent | Pink, `#F7A1FF`, for primary buttons and selected navigation. |
| Buttons | Rounded corners, consistent padding, and black labels on pink primary buttons. Show a progress state and prevent repeated submission while an action is pending. |
| Cards and floating elements | Use the same corner treatment and a consistent shadow below raised or moving elements. |
| Header | Keep the logo and account entry in consistent positions. Show the customer's name when available and a general welcome for guests. |
| Customer layout | Use a scrolling content area with bottom padding for the persistent navigation bar. Keep important actions visible without covering content. |
| Dashboard layout | Use tables and multiple columns on larger screens. On small screens, use stacked cards or clearly labeled scrollable tables while retaining the same actions and information. |
| Layout continuity | Preserve the familiar positions and behavior of existing controls unless a workflow requires a change. |

Reusable components are `PageShell`, `AccountHeader`, `NavigationBar`, `DrinkCard`, `PrimaryButton`, `LabeledInput`, `StatusBadge`, and `AsyncState`. Dashboard lists also share filtering, empty-state, and last-updated displays. Customer pages and dashboards use the same visual language.

### Flow and design for page layout

#### Navigation and access

| Entry/control | Destination and behavior |
| :---- | :---- |
| Logo | Home Page. |
| Account header | Account Page when signed in; Sign-In Page for a guest. |
| Home navigation | Home Page. |
| Drink navigation | Drink Design Page; restore the unfinished drink draft. |
| Cart navigation | Cart Page; display the current item count. |
| AI Chat navigation | AI Chat / Complaints Page. |
| Manager dashboard entry | Manager Dashboard for the assigned store. |
| Admin dashboard entry | Admin Dashboard for the assigned store, using the scope assumption below. |
| Repair schedule entry | Repair Schedule Dashboard for assigned stores. |
| Supply dashboard entry | Supply Dashboard for the assigned region and managed hubs. |
| Super-admin dashboard entry | Super Admin Dashboard; selecting a store opens that store's administrative view. |

* Show staff entries only when the authenticated user is authorized for them. A super admin enters administrative workflows through the super-admin dashboard rather than receiving every staff button in the customer navigation.
* Highlight the current main destination. Keep Cart selected during checkout and confirmation, as shown in the mockups. Account may have no selected bottom navigation item.
* Preserve cart contents and checkout selections when moving between pages. Form editors provide explicit Save and Cancel actions; leaving an editor must not silently save its changes.
* If a protected page requires sign-in, preserve the intended destination and return there after successful authentication. Default to Home when there is no previous destination.
* Hiding a button is not authorization. The server checks role and scope for every request, including requests reached through a direct link. Show an access-denied state without rendering protected data.
* Display store or region context on every staff page. An unauthorized or unavailable store must not cause the interface to fall back silently to a different store.

#### Home Page

* **Elements:** Logo/account header, popular-drink carousel, drink image, name, ingredient summary, price, Generate Drink button, and the main navigation.
* **Entry/data:** Load the available popular drinks. Show a general welcome for guests and the account name for signed-in users.
* **Actions:** Details opens Drink Design with the selected recipe. Generate Drink requests a suggestion and opens Drink Design for review. Neither action adds a purchase automatically.
* **Active orders:** Show an Active Order card for an outstanding order so customers can reopen its status and pickup instructions after closing Confirmation.
* **States:** Show loading placeholders while drinks load. On a load or generation failure, show a retry action. If no popular drinks are available, keep manual drink creation accessible.

#### Sign-In Page

* **Elements:** Logo, labeled username and password fields, Sign In button, and a "No account? Sign up" link.
* **Actions:** Validate required fields and submit credentials. Disable repeated submission during authentication.
* **Success:** Restore the intended destination, or open Home. Preserve the customer's cart.
* **Failure:** Show a clear authentication or connection error beside the form and allow retry.
* **Navigation:** Sign Up opens the Sign-Up Page. Back returns to the previous public page.

#### Sign-Up Page

* **Elements:** Name, username, email, password, password confirmation, required account agreement, Sign Up button, and Sign In link.
* **Validation:** Require the necessary fields, a valid email format, matching passwords, and the account agreement. Display server validation errors, including an unavailable username, beside the relevant field.
* **Success:** Show email-verification instructions, then provide a route to Sign In. Do not treat form submission alone as successful verification.
* **Failure:** Keep non-password entries available for correction and allow retry without duplicate submissions.
* **Design dependency:** Email is included because the high-level account module requires email confirmation, although the new sign-up mockup does not list an email field.

#### Account Page

* **Elements:** Name and edit control, saved drinks, ingredient preferences, location and notification settings, order-history access, and Sign Out.
* **Saved drinks:** Selecting a saved drink opens Drink Design with that recipe. Editing the saved-drink list and editing ingredient preferences are separate actions.
* **Preferences:** Allow ingredient likes/dislikes to be changed and saved. Cancel restores the previously saved values.
* **Settings:** Display the actual device/browser permission state. A location or notification toggle must not report permission granted when the device has denied it; explain how to change the device setting.
* **Save behavior:** Show success only after the server accepts the update. Keep unsaved edits available after a failure.
* **States/navigation:** Show an empty-state action when there are no saved drinks. Order history opens the customer's Order Details. Sign Out ends the session and returns to Home without retaining access to private account screens.

#### AI Chat / Complaints Page

* **Elements:** Conversation history, message field, Send button, and the relevant order reference when the conversation concerns an order.
* **Actions:** Reject blank messages. Show a sending state and a response-in-progress state. Preserve a failed message so the customer can retry it.
* **Order access:** Only offer order-specific actions after the backend confirms that the customer or guest is authorized to access that order.
* **Refund/remake flow:** Ask for the required order and issue information, submit an eligible request, and display its status. Human approval is required for complaint refunds; automatic eligible pre-preparation cancellations follow the order cancellation flow.
* **Status wording:** Distinguish "Request submitted," "Awaiting review," and a completed result. A chatbot response or submitted request must not be presented as a completed refund.
* **Navigation:** Keep access to the related Order Details and the main navigation.

#### Drink Design Page

* **Elements:** Existing drink visualization, size and ice controls, ingredient categories, search, selected ingredients, price estimate, ingredient/allergen information, and Add to Cart or Save Changes.
* **Entry modes:** Open a new draft, load a menu/generated/saved recipe, or load a cart item for editing. Retain the cart item identifier when editing.
* **Actions:** Selecting or removing an ingredient updates the draft and visualization. Search filters options in the current category without clearing selections in any category.
* **Validation:** Require a size and at least one soda before adding the drink. Show missing selections beside their controls. Clearly identify unavailable ingredients when store availability is known.
* **Create flow:** Add to Cart creates a new cart item and opens Cart after the addition succeeds.
* **Edit flow:** Save Changes replaces the selected cart item and returns to Cart. Cancel leaves the original cart item unchanged.
* **Failure:** Preserve the draft on load, generation, or save failures. Editing a previously purchased or saved recipe must not alter historical order contents.

#### Cart Page

* **Elements:** Drink image, full ingredient list, size, quantity, item price, Edit and Remove controls, subtotal, and Checkout.
* **Actions:** Edit opens Drink Design with the cart item identifier. Remove deletes that cart item and updates the subtotal. Quantity changes update the displayed amount.
* **Totals:** Label this amount Subtotal; display tax and the final amount during Checkout.
* **Navigation:** Checkout opens the Checkout Page and preserves the cart. A cart item must have its own identifier so two items with the same recipe can be edited independently.
* **States:** An empty cart displays a Create Drink action and disables Checkout. Explain any unavailable item and direct the customer to edit or remove it.

#### Checkout Page

* **Elements:** Store selector, pickup/start method, pickup time where applicable, order summary, subtotal, tax, final total, and payment controls.
* **Store selection:** Allow manual selection without location permission. With consent, use location to suggest stores and show relevant availability and pickup estimates.
* **Revalidation:** Changing the store, cart, or pickup time rechecks prices, ingredients, and available pickup options. Explain changed prices or unavailable items before allowing payment; do not silently substitute ingredients or stores.
* **Payment methods:** Offer card payment and supported wallet methods when available on the customer's device. Card details are collected through the payment provider's controls.
* **Submission:** Disable repeated payment submission while the attempt is pending. Retain a stable attempt identifier so retries refer to the same checkout attempt.
* **Confirmed:** Open Confirmation only when payment is confirmed and the order has been accepted.
* **Failed:** Keep the cart and selected options, explain the failure, and allow correction or retry.
* **Pending/offline:** Show that payment is awaiting confirmation and preparation has not started. Recover the existing attempt's status before allowing another purchase attempt. Queued payment is not a successful purchase.

| Start method | UI behavior |
| :---- | :---- |
| Manual | Explain that preparation waits for Start Order on the Active Order screen. |
| Scheduled | Offer valid pickup times for the selected store and show the chosen time in the summary. |
| Geolocation | Request consent and explain the server's conditions for starting preparation, including proximity and any scheduled-time restriction. If permission is unavailable or revoked, keep manual and scheduled alternatives accessible. |

The backend decides whether preparation may start. A client timer, displayed estimate, or location toggle cannot independently change fulfillment status.

#### Confirmation Page

* **Elements:** Thank-you message, order reference, store name/address, estimated pickup time, View Order action, and Close button.
* **Entry:** Render the accepted order returned by the backend, not a fresh interpretation of the cart.
* **Actions:** View Order opens Active Order / Order Details. Close returns Home, where the Active Order card remains available.
* **Cart behavior:** Clear only the cart items included in the accepted order. Pending or failed attempts must not clear the cart.
* **Guest behavior:** Preserve authorized access to the current guest order when this page closes; an account is not required to view its pickup information.

#### Active Order / Order Details

* **Elements:** Order reference, store/address, payment status, fulfillment status, estimated readiness, ordered drinks, and pickup instructions.
* **Fulfillment states:** Display scheduled, waiting to start, in-progress, ready, picked up, thrown out, or canceled according to the backend response. Keep payment status separate from these states.
* **Start action:** Show Start Order when manual start is permitted. Disable repeat requests while waiting and refresh status after the server accepts the action.
* **Cancellation:** Show Cancel Order only while eligible. Confirm the customer's intent, request cancellation, and display the returned cancellation/refund state. If preparation began before cancellation was accepted, refresh and explain the changed eligibility.
* **Pickup:** Show the pickup code/QR and cooler instructions when usable. Only mark pickup complete after the backend reports it.
* **Recovery:** Ready notifications and the Home Active Order card open this screen. Guests use backend-authorized access to their current order rather than requiring account creation.
* **Navigation:** Completed orders expose eligible rating and support actions. A closed or reopened screen must not restart preparation or payment.

#### Rating

* **Placement:** Show an accessible rating control and optional comment within eligible Order Details rather than requiring another main navigation item.
* **Actions:** Submit a rating for a purchased drink and show success or a retryable error.
* **Validation:** The backend checks purchase eligibility and prevents duplicate rating records for the same user and drink.
* **Support:** Provide a separate support action. A rating submission must not imply that a refund or remake has been requested.

#### Manager Dashboard

* **Access/context:** Restrict data to the assigned store and keep its name visible.
* **Elements:** Revenue, inventory levels, machine status, active/past orders, cooler occupancy, wait/pickup statistics, alerts, and supply requests.
* **Inventory:** Show item, remaining stock, threshold, and last-updated information. Allow sorting by remaining stock. A supply request captures item, quantity, and destination store.
* **Orders/coolers:** Show active and scheduled orders prominently, retain past-order outcomes, and display occupied coolers with waiting duration.
* **Actions:** Selecting an alert opens its record. Refund requests open an order-specific review; show the submitted review result and eventual refund status.
* **Permissions:** Machine status is viewable here; repair updates are reserved for authorized repair staff. Managers do not receive account-creation controls.
* **States:** Treat loading failures separately from zero revenue, no orders, or empty inventory.

#### Admin Dashboard

* **Access/context:** Use assigned-store scope for this draft, as specified by the new UI section and the requirements access table. The conflicting high-level security table is recorded below.
* **Elements:** Manager-dashboard information plus account search and permitted account-management controls.
* **Flow:** Search accounts -> select an account -> inspect permitted details -> edit, freeze/unfreeze, remove, or create a manager account as authorized.
* **Confirmation:** Destructive actions identify the affected account and store before confirmation.
* **Save behavior:** Refresh the affected record after success. Preserve editable inputs after a failed save, and show permission failures without exposing other stores' data.

#### Super Admin Dashboard

* **Elements:** Searchable store list showing store name, location, and region.
* **Flow:** Select a store -> open its administrative view -> return to the store results. Preserve search and filters on return.
* **Context:** Display the selected store on every detail screen. Clear the previous store's data before loading another so stale content is not labeled as belonging to the new store.
* **Additional controls:** Provide separate store/hub registration and store-key revocation entry points for the responsibilities described in the high-level security section. Identify the affected store before confirming revocation.
* **States:** Distinguish no matching stores from failed or incomplete search results. Show unavailable stores explicitly rather than hiding them from a nationwide view.

#### Repair Schedule Dashboard

* **Access/context:** Limit the list and details to assigned stores. Label See All Stores as See All Assigned Stores.
* **Elements:** Priority list, filters, CSV import, route optimization, and machine-detail access. Each row/card includes store, machine, recorded status, status date, service deadline, and warning time remaining when applicable.
* **Detail flow:** Select a repair -> view machine details/history -> update an allowed status or schedule work -> save -> refresh the details and priority list.
* **Statuses:** Present machine operating condition separately from maintenance-record status until their mapping is defined. Do not silently collapse the CSV status codes into the shorter operating-condition list.
* **Deadlines:** Show backend-provided service deadlines and overdue indicators, including the specified error and scheduled-service limits. Display the warning countdown and shutdown state, but leave safety enforcement to the machine/backend.
* **CSV import:** Select file -> validate -> show row/field errors or success. Invalid imports save no records. Successful imports refresh the affected schedule.
* **Route optimization:** Generate an itinerary across assigned stops, show travel order and service constraints, and let the user review it before applying the schedule.
* **States:** Distinguish no scheduled work from unavailable data; failed updates must not appear as completed repairs.

#### Supply Dashboard

* **Access/context:** Show the assigned region and managed hubs. Nationwide inventory access is not implied by the words "all stores"; show only authorized locations and eligible cross-region coordination information.
* **Elements:** Hub/store inventories, low-stock alerts, supply requests, shipments, recurring schedules, CSV import, usage forecasts, Auto Route, and manual routing.
* **Inventory flow:** Select a location -> inspect stock and last-updated information -> create a delivery or recurring supply schedule.
* **Manual routing:** Collect source, destination, items, quantities, and date. Show delivery distance, available stock, and any validation errors before commitment.
* **Auto Route:** Generate a reviewable proposal. Display its source, destination, supplies, quantities, and timing; require an explicit save action to commit it.
* **Constraints:** Prevent unsupported transfers, insufficient quantities, unauthorized destinations, and hub deliveries beyond the specified 1,000-mile limit. Revalidate a proposal before saving if inventory has changed.
* **Forecast flow:** Import usage CSV -> validate -> show errors or successful import -> generate forecast -> review forecast -> create/update a supply schedule.
* **CSV failures:** Identify row, field, and reason; invalid imports save no records.
* **States:** Keep failed imports, forecasts, and routes retryable. Show shipment status as planned, in transit, delivered, or canceled according to the backend.

### UI state and action contracts

The following contracts describe the information exchanged by UI actions. They are proposed frontend/service boundaries, not existing method names or a replacement for backend interface design.

| State/action | Required information | Expected UI result |
| :---- | :---- | :---- |
| Drink draft | Create/edit mode, cart item identifier when editing, size, ice, ingredients | Remains editable until Add or Save succeeds. Canceling an edit preserves the original item. |
| Cart item | Stable item identifier, recipe, quantity, displayed price | Identical recipes remain independently editable cart entries. |
| Checkout draft | Cart items, selected store, start method, pickup time, current quote | Cart, store, or time changes trigger revalidation before payment. |
| `submitCheckout()` | Valid checkout draft and stable checkout-attempt identifier | Confirmed, pending, or failed state; retries must not create duplicate purchases. |
| `loadOrder()` | Order identifier and authorized account/guest access | Separate payment and fulfillment status, pickup details, and currently permitted actions. |
| `saveMachineUpdate()` | Machine identifier, permitted status change, and notes | Refresh machine details and priority list only after acceptance. |
| `importCsv()` | Import type and selected file | Import status with row/field errors or a successful result; refresh affected data after success. |
| `previewSupplyRoute()` | Source, destination, items, quantities, and date | Eligible proposal or validation errors before commitment. |

### Loading, empty, error, and recovery states

| State | Required behavior |
| :---- | :---- |
| Loading | Show progress where data will appear. Keep unrelated navigation usable. |
| Empty | Explain the absence of records and offer a relevant action, such as Create Drink or Import Schedule. |
| Validation error | Identify the field and correction needed; retain other valid input. |
| Request failure | Explain that the action did not complete or could not be confirmed. Offer retry without duplicating payments, orders, imports, or saved actions. |
| Stale/partial data | Show last-updated information and identify unavailable stores. Never represent missing records as zero inventory or zero revenue. |
| Session expired | Request sign-in for protected actions and restore the intended destination afterward without exposing previously cached private data. |
| Access denied | Show a clear access message and a safe navigation option; do not render protected details. |
| Permission denied | Keep manual store selection and non-location ordering options accessible when location is unavailable. |
| Success | Show the accepted result and refresh the affected record; do not announce success merely because the user clicked a button. |


## Database tables

<!-- TODO: Fill in fields, data types, and constraints for each table. -->

### User Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Preference Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Order Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Drink Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Inventory Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Payment Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Notification Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Code Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Revenue Table

| Field Data | Data Type | Constraints |
| :---- | :---- | :---- |
| | | |

### Inventory (items that must be in the database)

| Sodas | Syrups | Add-ins |
| :---- | :---- | :---- |
| | | |

### Backend UML

<!-- TODO: diagram -->

### Module functions

<!-- TODO: Diagram or list of functions for each module. -->

#### Manager Dashboard Module

* TODO

#### User Management Module

* TODO

#### Order Management Module

* TODO

#### Soda Catalog Module

* TODO

#### AI Recommendation Module

* TODO

## System performance

<!-- TODO: Expected bottlenecks and how the system will handle load (scaling, caching, indexing, etc.). -->

## Security risks

<!-- TODO: Overview of the security model. -->

### Authentication and authorization

* TODO

### Data encryption

* TODO

### Compliance

* TODO

### Sensitive data

* TODO

### Privacy

* TODO

## Programming languages, libraries, frameworks, and third-party systems

### Front-End

* Framework:
* Languages:

### Middle-End

* Framework:
* Languages:

### Back-End

* Framework:
* Database:
* Languages:

### APIs & External Services

<!-- TODO: For each service, what it is used for and the integration steps. -->

* Payment system:
* Geolocation:
* Random drink generation:
* Complaints chatbot:
* Loading screens:

## Deployment plan

### 1. Development Environment Setup

* TODO

### 2. Staging Environment

* TODO

### 3. User Acceptance Testing (UAT)

* TODO

### 4. Production Environment Setup

* TODO

### 5. Production Deployment

* TODO

### 6. Post-Deployment Monitoring & Maintenance

* TODO

### 7. Scaling & Future Enhancements

* TODO
