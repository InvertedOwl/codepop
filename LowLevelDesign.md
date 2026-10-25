# CodePop Low Level Design Document

## Introduction

<!-- TODO: Purpose of this document, what it covers, and who it is for. -->

## Backlog development plan

## 1. Sprint Breakdown

The development plan uses the MoSCoW prioritization system defined in the Requirements Document:

- **Must Have (M):** Essential functionality required for the system to meet its core requirements.
- **Should Have (S):** Important functionality that improves usability, accessibility, performance, or operational efficiency.
- **Could Have (C):** Desirable additions that can be implemented after the essential functionality is established.

The work is divided into three proposed sprints. Each sprint builds on the previous sprint, with the highest-priority functionality implemented first. Any unfinished Must Have tasks take precedence over lower-priority work.

### Sprint 1 - Core Application and Ordering (M)

**Proposed length:** 1 week  
**Goal:** Establish the foundation of CodePop and implement the basic customer ordering workflow.

Primary deliverables:
- Establish the project structure, navigation, and communication between the front end, application services, and database.
- Implement customer access, account creation, and authentication.
- Implement manual drink creation, AI-randomized drink generation, and cart management.
- Implement store selection, checkout, payment processing, and basic order confirmation.
- Establish initial security, validation, and error-handling mechanisms.
- Create the initial data structures needed for users, drinks, orders, payments, and inventory.

**Sprint completion criteria:** A customer can access CodePop, create or customize a drink, add drinks to a cart, select a store and order timing option, complete checkout, and receive an order confirmation. Payment must be confirmed before preparation begins.

### Sprint 2 - Store Operations and Required System Integration (S)

**Proposed length:** 1 week  
**Goal:** Complete remaining Must Have requirements and implement important operational and usability features.

Primary deliverables:
- Complete store-level order processing, pickup codes, and order status tracking.
- Implement the required manager and administrative functionality.
- Establish regional peer-to-peer synchronization and store operation during network outages.
- Implement inventory tracking, low-stock notifications, CSV ingestion and validation, and machine safety enforcement.
- Complete role-based access restrictions and cross-store customer account access.
- Improve accessibility and browser compatibility.
- Implement geolocation-assisted store selection and order-start behavior.
- Complete integration and performance testing of the core system.

**Sprint completion criteria:** Core ordering works with store operations, the required roles have appropriate access, and the system's essential inventory, synchronization, safety, and offline-operation requirements have been implemented and tested. Should Have features are included where time permits, but must not displace unfinished Must Have requirements.

### Sprint 3 - Enhancements and Finalization (C)

**Proposed length:** 2 weeks  
**Goal:** Implement optional enhancements, improve the overall user experience, and resolve outstanding defects.

Primary deliverables:
- Implement the preset and seasonal drink menu.
- Add customer ratings and optional saved payment methods.
- Implement optional customer support enhancements and additional pickup-time conveniences.
- Add optional logistics and inventory analytics enhancements.
- Complete remaining interface refinements and regression testing.
- Resolve outstanding defects, update documentation, and verify that completed features meet their acceptance criteria.

**Sprint completion criteria:** The team has completed the agreed optional enhancements where feasible, verified the core application through regression testing, and documented any deferred tasks or known limitations.

## 2. Sprint Tasks Outline

Tasks are grouped by Front-End, Middle-End, and Back-End responsibilities to match the team's existing planning framework. These categories describe primary ownership; tasks that cross boundaries require coordination between teams.

### Sprint 1 - Core Application and Ordering (M)

#### Front-End Team
- Establish the shared application layout, navigation, and routing between pages.
- Create the home page and basic customer access screens.
- Create the sign-up and sign-in interfaces.
- Create the drink creation interface, including soda, ice, syrup, cream, and add-in selections.
- Create the AI-randomized drink interface with options to review, edit, and regenerate a drink.
- Create the cart interface, including edit and remove actions.
- Create the store selection, checkout, payment, and order confirmation interfaces.
- Implement responsive layouts and clear validation and error messages.

#### Middle-End Team
- Implement account creation, sign-in, session handling, and basic account access.
- Implement the business logic for manual drink creation and ingredient selection.
- Implement AI-randomized drink generation and convert generated results into a consistent drink format.
- Implement cart operations, including adding, editing, and removing drinks.
- Implement order creation and validation.
- Implement store selection and initial order timing logic.
- Integrate the payment provider and handle successful, failed, and canceled payments.
- Ensure that an order cannot begin preparation until payment has been confirmed.
- Generate order confirmation information and a pickup code.
- Implement input validation and user-facing error responses.

#### Back-End Team
- Establish the application database and initial data-access functions.
- Create the initial data structures for users, drinks, orders, payments, and inventory.
- Define the interfaces used by the front end and application services.
- Provide initial store, menu, and ingredient data for development and testing.
- Implement persistence for customer accounts, drink configurations, and orders.
- Implement secure handling of credentials and sensitive information.
- Prepare test data and verify that core data operations work correctly.

### Sprint 2 - Store Operations and Required System Integration (S)

#### Front-End Team
- Create or complete the customer account and profile interfaces.
- Add drink preferences and saved-drink functionality.
- Complete the order confirmation screen, preparation status, estimated completion time, and pickup-code display.
- Create the manager dashboard for store inventory, order flow, machine status, complaints, and revenue.
- Create the administrative interface for managing authorized user accounts.
- Create the logistics dashboard for regional inventory and supply information.
- Create the repair staff interface for machine status and maintenance schedules.
- Add geolocation permission handling, nearby-store suggestions, and manual store selection.
- Add appropriate accessibility support and test the interface against WCAG 2.1 requirements.
- Test navigation, validation, and major user workflows across supported browsers.

#### Middle-End Team
- Implement order fulfillment and order-status transitions at the selected store.
- Implement order-start behavior for immediate, scheduled, and permitted geolocation-assisted preparation.
- Implement pickup-code validation and completed-order handling.
- Implement saved drinks and customer preferences, including access across store locations.
- Implement role-based authorization for managers, admins, super admins, logistics managers, and repair staff.
- Implement manager operations for inventory, complaints, revenue, and refunds.
- Implement regional supply coordination and store-to-store communication.
- Implement inventory usage analysis and low-stock notification logic.
- Implement CSV import validation and clear reporting of invalid records.
- Implement machine maintenance scheduling and automatic enforcement of machine safety requirements.
- Implement offline operation and synchronization behavior when network connectivity returns.
- Integrate required operational services and complete the remaining Must Have business logic.

#### Back-End Team
- Complete the data structures and persistence functions needed for store operations, inventory, machine status, pickup, and regional supply.
- Implement store-level data access restrictions and support global customer accounts.
- Implement regional peer-to-peer synchronization and conflict-reconciliation support.
- Support the CSV import pipeline for supply usage and machine maintenance data.
- Implement notification storage and delivery support for low inventory and other operational alerts.
- Add the data-access functions needed for manager, administration, logistics, and repair staff dashboards.
- Prepare representative multi-store test data, including regional supply hubs and stores.
- Test synchronization performance, offline recovery, CSV validation, access boundaries, and machine safety behavior.

#### Sprint 2 Integration and Verification
- Verify that a successful payment is required before drink preparation begins.
- Verify that a customer can order from different store locations using the same account.
- Verify that store-level managers cannot access another store's restricted information.
- Verify that store nodes can continue essential operations during a network outage and synchronize when connectivity returns.
- Verify that regional status changes synchronize within five seconds under normal network conditions.
- Verify CSV processing and line-by-line validation against the requirements.
- Verify that machines operating in a warning state are shut down when the permitted service threshold expires.

### Sprint 3 - Enhancements and Finalization (C)

#### Front-End Team
- Implement the preset and seasonal drink menu.
- Add drink ratings and rating summaries.
- Add optional saved payment-method selection if supported by the chosen payment integration.
- Implement the customer support and complaints interface.
- Add additional pickup-time conveniences and optional interface refinements.
- Complete final visual, navigation, and accessibility improvements.
- Perform end-to-end and regression testing across the supported interfaces.

#### Middle-End Team
- Implement preset menu retrieval and ordering.
- Implement drink rating submission and rating summaries.
- Implement the customer support chatbot, including guidance for eligible refunds and drink remakes.
- Ensure that refund decisions remain subject to the required eligibility checks and human involvement.
- Implement optional pickup and scheduling refinements.
- Add optional supply-hub stock and delivery recommendations where feasible.
- Complete error handling, integration testing, and defect fixes.

#### Back-End Team
- Add persistence and data-access support for ratings and preset menu features.
- Complete any optional data structures required for enhanced reporting.
- Optimize database operations and resolve performance bottlenecks found during testing.
- Verify that the application maintains data consistency across store and regional systems.
- Support final integration, regression testing, and documentation updates.

## 3. All Tasks Outline

This section is the consolidated feature backlog. Tasks are tagged with the priority assigned by the Requirements Document wherever that document provides a clear priority. Tasks without a separately specified priority inherit the priority of the requirement they support.

### Redirects and Navigation

- **(M)** Provide navigation between the primary customer workflows.
- **(M)** Ensure that users can return to the home page and navigate between drink creation, cart, checkout, and confirmation.
- **(M)** Display clear loading, success, and error states during navigation and requests.
- **(M)** Prevent invalid actions when required data is missing or an operation fails.
- **(S)** Refine transitions and loading indicators for a more consistent user experience.

### Home

- **(M)** Provide entry points for manual drink creation and AI-randomized drinks.
- **(M)** Allow customers to begin ordering without requiring an account.
- **(M)** Provide access to account features for signed-in customers.
- **(M)** Display available ordering options and the current order flow.
- **(C)** Add promotional or seasonal menu entry points when the preset menu is implemented.

### Sign Up / Create Account

- **(M)** Collect the required customer account information.
- **(M)** Validate required fields and reject duplicate account identifiers.
- **(M)** Store credentials using the framework's secure password-handling mechanisms.
- **(M)** Protect account information and use secure communication.
- **(M)** Support account access across all store locations.
- **(S)** Add email confirmation and enhanced account-input validation if included in the team's implementation scope.
- **(S)** Provide a new-user tutorial after registration.

### Sign In

- **(M)** Authenticate registered customers and authorized staff.
- **(M)** Display clear error messages for invalid credentials.
- **(M)** Support appropriate session handling and account protection.
- **(M)** Apply role-based access to account and operational features.
- **(M)** Allow customers to access their saved account information from any supported store location.

### Complaints and Customer Support

- **(S)** Provide an accessible customer support chatbot.
- **(S)** Accept customer questions and return responses within the required response-time target.
- **(S)** Guide eligible customers through the refund process.
- **(S)** Support requests for drink remakes without charging the customer again when the request meets the applicable requirements.
- **(S)** Require human involvement in refund processing.
- **(C)** Add optional support enhancements beyond the required refund and remake workflows.

### Saved Drinks / Favorites

- **(M)** Allow registered customers to save drinks to their accounts.
- **(M)** Allow customers to view, edit, and remove saved drinks.
- **(M)** Allow customers to add a saved drink to the cart.
- **(M)** Check ingredient availability at the selected store before checkout.
- **(M)** Keep saved drinks associated with the customer's account rather than a single store.
- **(C)** Allow customers to create their own reusable preset collections if this enhancement is approved.

### Preferences

- **(M)** Provide the preference information needed by AI-randomized drink generation.
- **(M)** Ensure that AI-generated drinks follow the selected restrictions and available ingredients.
- **(S)** Allow customers to maintain richer lists of liked and disliked flavors and add-ins.
- **(S)** Keep registered customers' preferences available across store locations.
- **(S)** Provide controls for optional geolocation use and explain how location data affects ordering.

### Preset Menu

- **(C)** Display a menu of preset drinks.
- **(C)** Include seasonal drinks where feasible.
- **(C)** Allow customers to review a preset drink before adding it to the cart.
- **(C)** Allow customers to edit a copy of a preset without changing the original menu entry.
- **(C)** Allow preset drinks to be saved as favorites where supported.

### Drink Creation

- **(M)** Allow customers to choose soda, ice amount, syrups, pump quantities, cream, and available add-ins.
- **(M)** Validate drink configurations against available ingredients and supported options.
- **(M)** Display matching ingredient options as the customer searches or changes selections.
- **(M)** Allow a completed drink to be added to the cart.
- **(M)** Allow customers to edit a drink before checkout.
- **(M)** Display understandable errors when a selected ingredient is unavailable or a configuration is invalid.

### Randomly Generated Drinks

- **(M)** Generate a drink using a valid combination of soda, ice, syrup, and add-ins.
- **(M)** Return the generated drink in a consistent format that the application can validate and display.
- **(M)** Allow customers to review, edit, and add a generated drink to the cart.
- **(M)** Allow customers to generate another drink.
- **(M)** Use available customer preferences when personalization is supported.
- **(M)** Provide a reasonable randomized option for customers without accounts using popular flavors or other available non-personalized inputs.
- **(M)** Handle generation failures without creating invalid drink objects or blocking the rest of the ordering process.

### Cart

- **(M)** Add multiple drinks to an order.
- **(M)** Display the selected drinks and their configurations.
- **(M)** Allow customers to edit and remove drinks.
- **(M)** Allow a drink to be saved as a favorite when applicable.
- **(M)** Prevent checkout when the cart is empty.
- **(M)** Validate drink availability before payment.
- **(M)** Allow customers to cancel or revise an order before payment.

### Purchase / Checkout

- **(M)** Calculate and display the order total.
- **(M)** Require a selected pickup location before payment.
- **(M)** Provide an order-start option and a future pickup-time option.
- **(M)** Prevent payment submission when required information is missing or invalid.
- **(M)** Integrate the payment provider and handle payment success and failure.
- **(M)** Confirm payment before the store begins preparing the order.
- **(M)** Support cancellation and refunds when the order is eligible and preparation has not begun.
- **(M)** Generate an order code after successful payment.
- **(C)** Allow customers to save a payment method for future use if supported by the payment provider.

### Geolocation / Start Order Creation

- **(S)** Request permission to use the customer's location before checkout when relevant.
- **(S)** Suggest nearby stores based on location and pickup timing.
- **(M)** Allow customers to select a store manually when location access is denied or unavailable.
- **(M)** Ensure that a store is selected before payment.
- **(S)** Use permitted location and preparation-time information to determine when an order should begin.
- **(M)** Provide a manual start option when location-based starting is not used.
- **(M)** Respect store opening hours and prevent immediate preparation when the store is closed.
- **(M)** Calculate scheduled preparation times using the selected pickup time and estimated preparation duration.

### Confirmation and Pickup

- **(M)** Display order confirmation after successful checkout.
- **(M)** Display the order code needed to retrieve the drink.
- **(M)** Show order status and an estimated preparation or pickup time when available.
- **(M)** Ensure the order code is associated with the correct order and pickup location.
- **(S)** Track how long completed drinks remain in pickup coolers.
- **(S)** Use pickup activity information to help assess cooler capacity needs.

### Ratings

- **(C)** Allow customers to rate drinks after an order.
- **(C)** Associate submitted ratings with the correct drink.
- **(C)** Display aggregate ratings where appropriate.
- **(C)** Prevent invalid or duplicate rating actions according to the team's chosen rules.

### Admin Dashboard

- **(M)** Allow authorized admins to view and manage accounts within their permitted scope.
- **(M)** Support adding or modifying authorized staff accounts and permissions.
- **(M)** Support account removal or unlocking where required.
- **(M)** Restrict local administrators to their assigned store.
- **(M)** Allow super admins the broader access defined by the requirements.
- **(M)** Record or otherwise protect sensitive administrative actions as appropriate to the implementation.

### Manager Dashboard

- **(M)** Display store inventory and ingredient levels.
- **(M)** Display order flow and relevant store operational status.
- **(M)** Display revenue and payment information for the manager's store.
- **(M)** Notify managers when stock requires attention.
- **(M)** Support eligible refunds.
- **(M)** Display relevant machine status and operational alerts.
- **(M)** Restrict each manager to their assigned store's information.

### Inventory Tracking and Supply Coordination

- **(M)** Track ingredient and syrup levels for each store.
- **(M)** Record inventory usage and relevant stock changes.
- **(M)** Analyze ingredient usage at least daily.
- **(M)** Notify the store manager when estimated stock falls below two days of expected usage.
- **(M)** Allow managers and logistics staff to coordinate replenishment with the appropriate regional supply hub.
- **(M)** Support store-to-store and store-to-hub status synchronization.
- **(C)** Recommend whether additional stock should come from a supply hub or an external supplier using available stock and delivery information.

### Regional Supply Hubs and Peer-to-Peer Synchronization

- **(M)** Support multiple stores and at least seven regional supply hubs.
- **(M)** Support communication between stores within their region and with their regional supply hub.
- **(M)** Avoid relying on a central server to relay all regional store-to-store communication.
- **(M)** Allow each store to continue essential ordering and operational functions during network outages.
- **(M)** Synchronize and reconcile relevant order and supply information when connectivity returns.
- **(M)** Synchronize regional status updates within five seconds under normal network conditions.
- **(S)** Verify the 1,000-mile supply-hub delivery-radius constraint and support nationwide scaling.

### Repair Staff and Machine Maintenance

- **(M)** Track machine status and maintenance schedules for assigned store locations.
- **(M)** Restrict repair staff to the locations and machines they are authorized to manage.
- **(M)** Import maintenance records and report invalid data.
- **(M)** Enforce the required machine safety rule: a machine in a warning state must shut down when the permitted service threshold expires.
- **(S)** Optimize repair routes across assigned store locations within the specified performance target.

### CSV Import and Data Validation

- **(M)** Support CSV uploads for supply usage and machine maintenance records.
- **(M)** Validate records before applying changes to existing data.
- **(M)** Report invalid entries with line-specific error messages.
- **(M)** Avoid corrupting existing database state when an upload contains invalid records.
- **(M)** Meet the requirement to process and validate files of up to 10,000 records within two seconds.

### Security, Reliability, and Testing

- **(M)** Protect sensitive data using secure communication and appropriate data-handling practices.
- **(M)** Enforce role-based permissions and store-level data boundaries.
- **(M)** Validate customer inputs and handle failures with clear error messages.
- **(M)** Test payment, order creation, pickup-code handling, and cancellation eligibility.
- **(M)** Test offline store operation and synchronization recovery.
- **(M)** Test machine safety enforcement and CSV validation.
- **(S)** Test cross-browser compatibility and WCAG 2.1 accessibility.
- **(S)** Test scalability and route-optimization performance against the requirements.
- **(C)** Complete optional feature testing and final interface refinements.

## 4. Task Dependencies and Completion Rules

The following dependencies establish the intended implementation order:

1. **Project structure and interfaces:** The teams agree on component boundaries, data contracts, and how the front end communicates with application services.
2. **Core data and application services:** Account, drink, order, payment, and inventory data operations are implemented.
3. **Customer ordering workflow:** The front end integrates with drink creation, cart, store selection, and checkout services.
4. **Store operations:** Order fulfillment, pickup codes, inventory updates, and machine status are integrated with the ordering workflow.
5. **Regional operations:** Peer-to-peer communication, offline recovery, supply coordination, and role-specific dashboards are integrated.
6. **Verification and enhancements:** The team tests the Must Have requirements before prioritizing Should Have and Could Have features.

Each task should be considered complete only when its implementation is integrated with the relevant components, its expected behavior has been tested, errors are handled appropriately, and any necessary documentation has been updated.

Sprint assignments are provisional. If the team identifies a dependency that prevents a feature from being completed in its assigned sprint, the dependency should be documented and the work reordered without silently lowering the priority of a Must Have requirement.

## 5. Scope Notes and Open Decisions

- The team should confirm the exact sprint lengths and distribute ownership based on available time and team capacity.
- The deployment model for shared application services, local store systems, and regional synchronization must be agreed upon before implementation details are finalized.
- The technology and provider choices for payments, geolocation, AI services, and notifications should follow the team's approved architecture decisions.
- The Requirements Document includes both customer-facing features and operational requirements for inventory, regional supply, machine maintenance, CSV imports, and offline operation. These operational requirements must remain part of the task backlog even when the example outline emphasizes customer-facing pages.
- Any differences between the Low-Level Design and the Requirements Document should be resolved in favor of the approved requirements, or explicitly reviewed and agreed upon by the team.

## System architecture

### 1. Architectural Overview

CodePop uses a distributed client-server architecture with modular application services, independent store-level systems, and peer-to-peer communication between stores and regional supply hubs. The architecture is designed to support customer ordering, automated drink fulfillment, multi-store operations, and regional supply coordination while reducing dependence on a single central server.

The system is organized into four principal areas:

1. **Client Applications:** Responsive React interfaces for customers and authorized personnel. These interfaces provide ordering, account management, store dashboards, logistics tools, and maintenance workflows according to each user's permissions.
2. **Application Services:** Django/Python services responsible for application APIs, authentication, authorization, order coordination, AI functionality, and communication with external providers. Services must distinguish operations that require network access from those that can be performed locally.
3. **Store Systems:** Independent systems deployed at individual locations. Each store maintains its own PostgreSQL database and handles local inventory, order fulfillment, machine status, pickup management, and store-specific reporting. Local operations should not require continuous connectivity to other stores.
4. **Regional Systems:** Peer-to-peer communication and supply hub functionality used to exchange inventory and supply status, coordinate regional logistics, and reconcile information following network interruptions.

The system will use React for the client interface, Django for backend services, PostgreSQL for persistent relational data, and Python-based machine-learning components where appropriate. External integrations will include payment processing, mapping/geolocation, and notification services as required by the approved requirements.

### 2. Component Responsibilities

**Client Interface**

The client interface presents information and collects user input. It communicates with backend APIs for operations that require application services and displays success, error, and pending states. The interface must not be treated as the authority for permissions, payment status, inventory availability, or machine safety.

**Application API and Business Logic**

Django provides the primary API and business-logic layer. It validates incoming requests, applies authorization rules, coordinates application workflows, and accesses the appropriate local or remote system. API contracts must define request formats, response formats, error behavior, and authentication requirements.

**Identity and Authorization**

The identity component manages user accounts, authentication, preferences, and role-based permissions. Authorization must also consider the scope of a user's assigned store or region. Local managers and administrators must not gain access to other stores' restricted data merely because the application supports multiple locations.

**Order Management**

The order component coordinates cart submission, payment confirmation, store selection, scheduling, preparation status, cancellation eligibility, and pickup-code issuance. The selected store is responsible for local fulfillment. Order state transitions must be validated by the backend or authoritative store system rather than relying solely on client-side behavior.

**AI Services**

AI functionality is divided by responsibility into drink generation and personalization, customer support assistance, and inventory-usage analysis. These components receive defined inputs and return validated results to the appropriate application workflow. AI output must not independently authorize financial transactions, bypass permissions, or override machine safety controls.

**Store Operations**

Each store node manages its local inventory, orders, automated beverage equipment, pickup coolers, and operational records. The store node is authoritative for the local resources it controls. Critical safety enforcement must continue locally if network connectivity is lost.

**Regional Communication and Supply Hubs**

Stores communicate directly with regional peers to exchange required operational updates without routing all synchronization through a central database. Regional supply hubs coordinate stock distribution and logistics within their assigned regions. Regional communication must support delayed messages, reconnection, and reconciliation of changes made while disconnected.

**External Integrations**

External providers are accessed through controlled integration interfaces. Payment processing returns authoritative payment status; mapping services support location and routing features; notification services deliver appropriate messages. Provider failures must be handled explicitly so that unavailable external services do not cause unsafe or inconsistent local operations.

### 3. Component Interaction

The normal customer ordering flow is as follows:

1. The customer uses the React interface to create a drink, review the cart, select a store, and choose an available pickup option.
2. The client submits the request to the application API.
3. The application validates the request and verifies the user's permissions and selected store.
4. The payment integration processes the transaction and returns its status.
5. After payment confirmation, the order is authorized for fulfillment and transferred to the selected store's local order-processing system.
6. The store checks local operational constraints, including ingredient availability, machine status, and pickup capacity, before preparing the order.
7. The store records preparation and pickup status and provides the appropriate order-ready information and pickup code.
8. Relevant store changes are synchronized with regional peers when connectivity permits.

The exact ordering and payment sequence must be defined carefully to prevent duplicate charges, duplicate orders, or preparation without confirmed payment. Where an external provider is unavailable, the system must preserve a clear pending or failed state rather than incorrectly treating a transaction as successful.

![Component Diagram](misc/componentDiagram.png)

### 4. Offline Operation and Synchronization

Each store node must maintain the information and functionality needed for its approved local operations during network interruptions. Store-local order processing, inventory operations, and machine safety must not depend on a remote store or central database being continuously available.

When connectivity is restored, nodes exchange missed changes and reconcile shared data according to an explicitly defined synchronization protocol. The protocol must define record ownership, identifiers, duplicate-message handling, conflict resolution, and recovery behavior. The implementation must meet the requirement for regional status synchronization within five seconds under normal network conditions.

Offline operation does not imply that every function can be completed without a network. For example, card payments must not be treated as confirmed without authoritative provider confirmation. Such operations should remain pending or unavailable until their prerequisites are satisfied.

### 5. Architectural Constraints

The detailed design must preserve the following requirements:

- No single central CodePop database is required for all store operations.
- Each store maintains local operational capability and its own persistent data.
- Store-to-store regional synchronization occurs directly rather than requiring a central server to relay every update.
- User profiles and preferences remain accessible across locations through the distributed data design.
- Store-level and regional permissions restrict access to the appropriate data.
- Payment confirmation precedes drink preparation.
- Automated machine safety rules are enforced locally and cannot be overridden by AI output or client requests.
- External service failures, network partitions, and synchronization delays have defined handling behavior.
- Component interfaces remain modular so that individual services can be tested and maintained independently.

### 6. Relationship to Other Low-Level Design Sections

This architecture defines component responsibilities and communication boundaries. The database design section specifies tables, keys, relationships, and persistence details. The backend UML and module-function sections define internal classes and operations. The security section specifies authentication, authorization, encryption, and threat mitigations. The integration section defines provider-specific interfaces, while the deployment section explains how components are installed, configured, monitored, and recovered.

These sections should use consistent terminology and should not independently introduce conflicting assumptions about data ownership, network dependencies, or component responsibilities.

## Subsystems and UML class diagrams

<!-- TODO: Add or update diagrams and describe each subsystem. -->

### App objects

<!-- TODO: diagram -->

### Main user flow

<!-- TODO: diagram -->

## User interfaces

This section expands the screens and mockups in Section 7 of [RealHighLevelDesign.md](RealHighLevelDesign.md) into page behavior, navigation, UI state, and interaction contracts. It also covers the ordering, maintenance, and supply workflows required elsewhere in that document and in [RequirementsDoc.md](RequirementsDoc.md).

The component and function names below describe the intended design; they do not imply that those interfaces already exist in the code. Unresolved differences between the source documents are recorded under Design assumptions and open decisions.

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
* **Inventory:** Show item, remaining stock, threshold, and last-updated information. Allow sorting by remaining stock. A supply request captures item, quantity, and destination store. List incoming shipments that are in transit, with a control to confirm each one when it arrives.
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

#### Customer flow diagram

```mermaid
flowchart TD
    Home["Home"] -->|"Details / Generate / Create"| Design["Drink Design"]
    Design -->|"Add to Cart / Save Changes"| Cart["Cart"]
    Cart -->|"Edit item"| Design
    Cart -->|"Checkout"| Checkout["Select store, pickup method, and payment"]
    Checkout --> Payment{"Payment and order result"}
    Payment -->|"Failed: retain selections"| Checkout
    Payment -->|"Pending"| Pending["Payment pending"]
    Pending -->|"Status resolved"| Payment
    Payment -->|"Confirmed and accepted"| Confirmation["Confirmation"]
    Confirmation -->|"View order"| Order["Active Order"]
    Confirmation -->|"Close"| Home
    Home -->|"Active Order card"| Order
    Order -->|"Ready"| Pickup["Pickup code and instructions"]
    Pickup -->|"Pickup confirmed"| Complete["Completed order / rating / support"]
```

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

### Design assumptions and open decisions

* **Admin scope:** Section 7 of the high-level design and the requirements access table specify an assigned-store admin; the high-level security table specifies nationwide access. This UI draft uses assigned-store access pending reconciliation.
* **Supply scope:** The UI wording says all hubs and store inventories, while access rules restrict logistics managers to a region and managed hubs. This draft uses authorized regional views. Revenue and account data are excluded from the logistics UI under the high-level security rules.
* **Transfer types:** The supply UI describes store-to-store transfers as well as hub deliveries, but the high-level Shipment model currently describes hub-to-store deliveries. Additional source/destination contracts are needed before enabling other transfer types.
* **Maintenance statuses:** CSV records use normal, repair-start, repair-end, warning, error, out-of-order, and schedule-service; the Machine model uses operational, warning, shut down, and under repair. Define the mapping and permitted transitions before implementing status editors. Service thresholds must come from configured backend rules.
* **Button contrast:** Use black text/icons on the pink accent to satisfy the stated high-contrast goal. This intentionally clarifies the contradictory button-color wording and differs from white labels in the mockups.
* **Payment labels:** The text names Google Pay and the mockup shows Apple Pay. The UI offers card payment and whichever wallet options are supported and available.
* **Manager navigation:** Include a manager dashboard entry even though the new high-level navigation list omits it.
* **Missing layouts:** AI Chat requires a page layout, and Supply requires a wireframe. The behaviors above define their required controls while their detailed layouts remain to be drawn.
* **Names and placement:** Account Page replaces Account User Home Page, and Checkout Page replaces Payment Page. Active Order / Order Details supplies the post-confirmation flow; Rating is a section of order details. Super Admin, Repair Schedule, and Supply are explicit dashboard destinations.

## Database tables

Note that these tables do not include the tables or fields marked _(S)_ or _(C)_ in the High Level Design. They may be added later to this document, but since they are not necessary, they are omitted for now.

Consult the High Level Design for descriptions of these tables and fields.

### Conventions

- **Primary keys:** Every `id` is a `UUID`, so store nodes never generate conflicting IDs while syncing or offline. Foreign keys are therefore also `UUID`. Most IDs are random (`uuid4`). A few tables use deterministic IDs (`uuid5`) instead (see Deterministic IDs below).
- **Sync fields:** Every synced table also has the following fields, which are not repeated in each table below. `syncOutbox`, `syncTombstone`, and `syncPeerState` are not synced, so they do not have them.

  | Field Data   | Data Type   | Constraints                     |
  | :----------- | :---------- | :------------------------------ |
  | updatedAt    | TIMESTAMPTZ | not null, default `now()`       |
  | originNodeId | UUID        | FK → `node.id`, not null        |
  | version      | BIGINT      | not null (hybrid logical clock) |

  `originNodeId` references `node` instead of `store`, since supply hub nodes also write synced data (e.g., shipments and forecasts) and are not stores.

  When a node applies a change from a peer, it copies `updatedAt` from the change instead of using the default `now()`, so every node records the same time for the same change.

- **Sync tiers:** Each table belongs to one of the tiers from the High Level Design's Data Access Layer. The tier decides which nodes hold a row, and therefore which foreign keys the database can enforce.
  - **Global** (every node): `userTable`, `emailConfirmationToken`, `revokedToken`, `pushDevice`, `staffAssignment`, `region`, `store`, `storeHours`, `supplyHub`, `node`, `ingredient`, `ingredientFlavorTag`, `preference`, `drink`, `drinkIngredient`, `favoriteDrink`, `rating`, `appeal`
  - **Store-local** (the node that owns it, usually a store, plus at least two peers in its region): `orderTable`, `orderItem`, `payment`, `refund`, `revenue`, `storeExpense`, `pickupCooler`, `qrCode`, `machine`, `maintenanceSchedule`, `machineStatusLog`, `supportTicket`, `chatMessage`, `notification`, `notificationIngredient`, `auditLog`, and `inventory` and `inventoryUsage` rows that belong to a store. Which peers back up each store is set in each node's configuration, not in the database.
  - **Regional** (the supply hub node and the stores in its region): `supplyForecast`, `supplySchedule`, `supplyUsageRecord`, `csvImport`, and `inventory` and `inventoryUsage` rows that belong to a supply hub
  - **Shipment** (every node in the receiving store's region and, for a shipment from a supply hub, every node in the hub's region): `shipment` and `shipmentItem`. Both ends of a shipment can therefore track it, even when the hub is in another region (UC-30). When the hub and the store are in the same region, this is the same as the regional tier. A `shipmentItem` goes to the same nodes as its shipment.
  - **Not synced:** `syncOutbox`, `syncTombstone`, `syncPeerState`
- **Change order:** Changes are applied in order of `version`. Two nodes can produce the same `version`, so ties are broken by comparing `originNodeId`. This gives every node the same order without a lock.
- **Timestamps:** All timestamps are `TIMESTAMPTZ` and stored in UTC, since stores span multiple time zones. Fields that only need a calendar day use `DATE`.
- **Money:** All prices and amounts of money are `NUMERIC(10, 2)` unless stated otherwise. Floating point types are never used for money because they cannot represent cents exactly.
- **Ingredient quantities:** Amounts of an ingredient are `NUMERIC(10, 2)`, measured in that ingredient's `unit`.
- **Enumerations:** Fields with a fixed set of values are `VARCHAR` with a `CHECK` constraint limiting them to the listed values (Django `choices`). The allowed values are listed in the Constraints column.
- **Foreign keys:** Foreign keys use `ON DELETE RESTRICT` (Django `models.PROTECT`) unless stated otherwise, so records referenced by orders, payments, or logs cannot be deleted. Rows are deactivated (`isActive = false`) or anonymized instead of deleted.
  - When a referencing row should outlive the row it references, the foreign key is nullable and uses `ON DELETE SET NULL`, so the history is kept.
  - `ON DELETE CASCADE` is only used for rows that are part of their parent (e.g., `drinkIngredient`, `chatMessage`).
  - `SET NULL` is not used where a `CHECK` requires the field, or on append-only tables. Those keep `RESTRICT`.
- **No hard deletes across nodes:** A `RESTRICT` check only sees the rows on the local node. If a row deleted on one node is still referenced on another node, the delete fails there when it syncs, and the nodes no longer match. Rows that can be referenced from another tier or another node's data are therefore never deleted: users are anonymized (see `userTable`), and stores, supply hubs, ingredients, drinks, and machines are deactivated. Orders are canceled, never deleted.
- **Applying deletes from sync:** A synced delete is applied through the Django ORM on every node, so each node runs the same `CASCADE` and `SET NULL` actions itself. Django runs these actions in Python rather than in the database, and its cascaded changes skip `save()`, so they are not written to `syncOutbox`. Only the original delete is sent.
- **Sync order:** Gossip can deliver a child row before its parent (e.g., an `orderItem` before its `drink`). All foreign keys are `DEFERRABLE INITIALLY DEFERRED` (Django's default on PostgreSQL), and each incoming batch is applied in one transaction, so order within a batch does not matter. This also allows the cycle between `orderTable.coolerId` and `pickupCooler.currentOrderId`. A row whose parent has not arrived yet is held and retried with a later batch. If the parent has a tombstone instead, the row follows the constraint on its fields, such as restricting when `RESTRICT`, setting to null when `SET NULL` or deleting on cascade when `CASCADE`.
- **References to data owned by other nodes:** A foreign key to store-local data from a row that is owned by another node (e.g., `rating.orderId`) cannot be enforced by the database, since the referenced row only exists on that store's node and its peers. These are stored as a `UUID` without a database constraint (Django `db_constraint=False`) and checked by the application when the row is created.
- **Deterministic IDs:** Rows that are identified by a unique combination of fields and can be created on more than one node use `uuid5` of those fields as their `id` instead of `uuid4`. Otherwise two stores adding the same row at the same time would create two IDs, and the unique constraint would fail when they sync. This applies to `preference`, `favoriteDrink`, `rating`, `staffAssignment`, `storeHours`, `ingredientFlavorTag`, `supplySchedule`, and `supplyUsageRecord`.
  - The fields an ID is built from are never updated. Otherwise the `id` would no longer match them, and a node creating the same row later would make a second one. To change one of these fields, the row is deleted and a new row is created.
  - Other tables use `uuid4`, since only one node creates the rows. This keeps the row IDs distinct, even for data such as two orders having the same user, store and time.
  - Because a deterministic ID is reused, a row that is deleted and then added again gets the same `id`. Tombstones (below) keep a late delete from removing the row that was added again.
- **Tombstones:** When a node deletes a row or applies a synced delete, it records the row's `id` and the delete's `version` in `syncTombstone`. Any incoming change to that row with an older `version` is ignored. Without this, a late update to a deleted row would be applied as an insert and bring the row back. In the same way, an incoming delete is ignored if its `version` is older than the row it would remove. Rows removed by a `CASCADE` also get tombstones, with the `version` of the delete that caused them. Tombstones are kept forever, since they are small and a change can arrive after any amount of time offline.
- **Unique fields on global tables:** `userTable.username`, `userTable.emailHash`, and `ingredient.name` are unique, but their rows use random IDs and can be created on any node. Two nodes can therefore create rows with the same value before they sync (e.g., two people signing up as the same username at different stores while offline). When a sync would break one of these constraints, the row created first (earlier `dateJoined` for users, `createdAt` for ingredients, with `id` breaking ties) keeps the value, and the other row's value is replaced. `store.name`, `supplyHub.name`, `region.name`, `supplyHub.regionId`, `node.storeId`, and `node.supplyHubId` also are unique and have random IDs as rows, but they are only created by a `super_admin`, so the conflict resolution scheme does not apply to them.
  - A name or username is replaced with `conflict-<id>`, which is unique and fits in every name field. A user is asked to choose a new username the next time they log in, and a super_admin is notified to rename an ingredient.
  - An `emailHash` is replaced with the HMAC of `conflict-<id>`, which still fits `CHAR(64)` but matches no real email. That account cannot log in by email until the user confirms a different one, but can still log in by username.
  - Every node applies the replacement itself when it detects the conflict, like the cascaded changes in "Applying deletes from sync", so it does not wait on another node that may be offline. The creation time and `id` never change, and `conflict-<id>` is built from the row's `id`, so every node makes the same replacement.
- **Append-only tables:** `machineStatusLog` and `auditLog` only allow `INSERT`. A trigger rejects `UPDATE`, `DELETE`, and `TRUNCATE`. A trigger is used instead of revoking privileges, since the table owner (the role Django migrates with) could grant them back to itself.
- **Multi-column constraints** (unique pairs and checks that involve more than one field) are listed below each table.

### Accounts and Locations

#### User Table (`userTable`)

`user` is a reserved word in PostgreSQL, so the table's name is `userTable` to prevent errors.

| Field Data          | Data Type    | Constraints                                                                                             |
| :------------------ | :----------- | :------------------------------------------------------------------------------------------------------ |
| id                  | UUID         | PK                                                                                                      |
| username            | VARCHAR(150) | not null, unique                                                                                        |
| name                | TEXT         | nullable (null once deleted), encrypted                                                                 |
| email               | TEXT         | nullable (null once deleted), encrypted                                                                 |
| emailHash           | CHAR(64)     | nullable (null once deleted), unique (hex HMAC-SHA256)                                                  |
| emailConfirmedAt    | TIMESTAMPTZ  | nullable (null until the current email is confirmed)                                                    |
| passwordHash        | VARCHAR(255) | not null (Argon2/PBKDF2)                                                                                |
| role                | VARCHAR(18)  | not null, one of `account_user`, `manager`, `logistics_manager`, `repair_staff`, `admin`, `super_admin` |
| regionId            | UUID         | FK → `region.id`, nullable                                                                              |
| homeStoreId         | UUID         | FK → `store.id`, not null                                                                               |
| isFrozen            | BOOLEAN      | not null, default `false`                                                                               |
| tokensValidAfter    | TIMESTAMPTZ  | not null, default `now()`                                                                               |
| agreementVersion    | VARCHAR(16)  | nullable (null until the account agreement is accepted)                                                 |
| agreementAcceptedAt | TIMESTAMPTZ  | nullable (null until the account agreement is accepted)                                                 |
| notificationsOptIn  | BOOLEAN      | not null, default `false`                                                                               |
| locationOptIn       | BOOLEAN      | not null, default `false`                                                                               |
| dateJoined          | TIMESTAMPTZ  | not null, default `now()`                                                                               |
| lastLogin           | TIMESTAMPTZ  | nullable (null until first login)                                                                       |
| deletedAt           | TIMESTAMPTZ  | nullable                                                                                                |

- `CHECK ((role = 'logistics_manager') = (regionId IS NOT NULL))`: only logistics managers have a region, and they must have one.
- `CHECK ((deletedAt IS NULL) = (email IS NOT NULL))`, `CHECK ((deletedAt IS NULL) = (emailHash IS NOT NULL))`, and `CHECK ((deletedAt IS NULL) = (name IS NOT NULL))`
- `CHECK ((agreementVersion IS NULL) = (agreementAcceptedAt IS NULL))`
- Lookups by email use `emailHash`.
- `name` is the name shown on the Sign-Up and Account pages and in the app header. It is personal data, so it is encrypted like `email`.
- `emailConfirmedAt` is set by `ConfirmEmail()` and cleared whenever `email` changes, so a new email must be confirmed again. `emailConfirmedAt IS NOT NULL` is what "the email is confirmed" means.
- `tokensValidAfter` revokes every login token the user already has at once (e.g., when the account is frozen or its staff assignments change). Every request rejects a token issued (`iat`) before this time. Revoking a single token (signing out) uses `revokedToken` instead.
- `agreementVersion` and `agreementAcceptedAt` record which version of the account agreement the user accepted and when, so acceptance can be shown later. A new version of the agreement is accepted again on the next login.
- `notificationsOptIn` and `locationOptIn` are the user's choices in the app's settings. They do not replace the device's own permission, which the app also checks.
- Users are never hard-deleted, since their orders, payments, ratings, and log entries are spread across many nodes (see Conventions). Deleting an account anonymizes it instead:
  - `deletedAt` is set, `username` is replaced with `deleted-<id>`, `name`, `email`, `emailHash`, and `emailConfirmedAt` are cleared, `passwordHash` is made unusable (Django `set_unusable_password`), and `tokensValidAfter` is set to the current time.
  - The node that handles the deletion also deletes the user's global `preference`, `favoriteDrink`, `staffAssignment`, `emailConfirmationToken`, and `pushDevice` rows and sets `rating.comment` to null. These changes sync to every node like any other change.
  - Each node handles the user's store-local rows that it owns when it receives the deletion: it deletes their `notification` rows and sets `chatMessage.message` to an empty string where `sender = 'user'`.
  - Every request checks `deletedAt` and `isFrozen`, so login tokens the user already has stop working right away instead of when they expire.
  - Everything else keeps referencing the anonymized row, which no longer holds any personal data. Clearing `emailHash` also lets the email be used for a new account.
- `deletedAt` was added to support account deletion. `isFrozen` is not used for this, since a frozen account can be unfrozen.

#### Email Confirmation Token Table (`emailConfirmationToken`)

| Field Data | Data Type   | Constraints                                        |
| :--------- | :---------- | :------------------------------------------------- |
| id         | UUID        | PK                                                 |
| userId     | UUID        | FK → `userTable.id`, not null, `ON DELETE CASCADE` |
| tokenHash  | CHAR(64)    | not null, unique (hex SHA-256 of the token)        |
| emailHash  | CHAR(64)    | not null (the `emailHash` the token was sent to)   |
| expiresAt  | TIMESTAMPTZ | not null                                           |
| usedAt     | TIMESTAMPTZ | nullable (null until the token is used)            |
| createdAt  | TIMESTAMPTZ | not null, default `now()`                          |

- `CHECK (expiresAt > createdAt)`
- Only a hash of the token is stored, so someone who reads the database cannot confirm an email with it. The token itself is only in the emailed link.
- `emailHash` ties the token to the email it was sent to. A token is only accepted while it matches the user's current `emailHash`, so changing the email makes older tokens useless.
- The table is global, so a confirmation link works at whichever node handles the request.

#### Revoked Token Table (`revokedToken`)

| Field Data | Data Type   | Constraints                                        |
| :--------- | :---------- | :------------------------------------------------- |
| id         | UUID        | PK                                                 |
| tokenId    | UUID        | not null, unique (the login token's `jti`)         |
| userId     | UUID        | FK → `userTable.id`, not null, `ON DELETE CASCADE` |
| expiresAt  | TIMESTAMPTZ | not null (the login token's `exp`)                 |
| createdAt  | TIMESTAMPTZ | not null, default `now()`                          |

- Every login token has a random `jti`. Signing out (`EndSession()`) adds a row here, and every request rejects a token whose `jti` is in this table.
- Revoking all of a user's tokens at once uses `userTable.tokensValidAfter` instead, so it does not need one row per token.
- The table is global, so a token signed out at one node stops working at every node once the row syncs. A row is not needed once `expiresAt` has passed, since the token is rejected as expired anyway. A nightly job on the node that created the row deletes it, and the delete syncs like any other change.

#### Push Device Table (`pushDevice`)

| Field Data  | Data Type   | Constraints                                        |
| :---------- | :---------- | :------------------------------------------------- |
| id          | UUID        | PK                                                 |
| userId      | UUID        | FK → `userTable.id`, not null, `ON DELETE CASCADE` |
| deviceToken | TEXT        | not null, unique                                   |
| platform    | VARCHAR(7)  | not null, one of `ios`, `android`, `web`           |
| createdAt   | TIMESTAMPTZ | not null, default `now()`                          |
| lastSeenAt  | TIMESTAMPTZ | not null, default `now()`                          |

- `deviceToken` is the push notification token (Firebase Cloud Messaging) for one of the user's devices. A user can have several devices.
- Push notifications are only sent while `userTable.notificationsOptIn` is true.
- A token the push service reports as invalid is deleted. Signing out on a device also deletes its row.

#### Staff Assignment Table (`staffAssignment`)

| Field Data | Data Type | Constraints                   |
| :--------- | :-------- | :---------------------------- |
| id         | UUID      | PK                            |
| userId     | UUID      | FK → `userTable.id`, not null |
| storeId    | UUID      | FK → `store.id`, not null     |

- Unique: `(userId, storeId)`

#### Region Table (`region`)

| Field Data | Data Type  | Constraints      |
| :--------- | :--------- | :--------------- |
| id         | UUID       | PK               |
| name       | VARCHAR(2) | not null, unique |

- Since each region is specified by a letter and not the city hub name, the `name` field is two characters long. This allows for many more regions to be added in the future for a small memory cost right now.

#### Store Table (`store`)

| Field Data | Data Type     | Constraints                                            |
| :--------- | :------------ | :----------------------------------------------------- |
| id         | UUID          | PK                                                     |
| name       | VARCHAR(100)  | not null, unique                                       |
| regionId   | UUID          | FK → `region.id`, not null                             |
| address    | TEXT          | not null                                               |
| timeZone   | VARCHAR(64)   | not null, IANA time zone name (e.g., `America/Denver`) |
| latitude   | NUMERIC(9, 6) | not null, between -90 and 90                           |
| longitude  | NUMERIC(9, 6) | not null, between -180 and 180                         |
| isActive   | BOOLEAN       | not null, default `true`                               |

- `NUMERIC(9, 6)` gives about 10 cm of precision, which is more than enough for nearby store suggestions and the 1,000-mile hub limit.
- `timeZone` was added so `storeHours`, which are in the store's local time, can be converted to and from UTC.
- The store's public key is stored in `node`, since supply hubs also need one.

#### Store Hours Table (`storeHours`)

One row per store per day of the week. A day with no row means the store is closed that day.

| Field Data | Data Type | Constraints                                    |
| :--------- | :-------- | :--------------------------------------------- |
| id         | UUID      | PK                                             |
| storeId    | UUID      | FK → `store.id`, not null, `ON DELETE CASCADE` |
| dayOfWeek  | SMALLINT  | not null, between 0 (Monday) and 6 (Sunday)    |
| openTime   | TIME      | not null, in the store's local time            |
| closeTime  | TIME      | not null, in the store's local time            |

- Unique: `(storeId, dayOfWeek)`
- `CHECK (openTime <> closeTime)`. If `closeTime` is earlier than `openTime`, the store closes after midnight.

#### Supply Hub Table (`supplyHub`)

| Field Data | Data Type     | Constraints                                            |
| :--------- | :------------ | :----------------------------------------------------- |
| id         | UUID          | PK                                                     |
| name       | VARCHAR(100)  | not null, unique                                       |
| regionId   | UUID          | FK → `region.id`, not null, unique                     |
| address    | TEXT          | not null                                               |
| timeZone   | VARCHAR(64)   | not null, IANA time zone name (e.g., `America/Denver`) |
| latitude   | NUMERIC(9, 6) | not null, between -90 and 90                           |
| longitude  | NUMERIC(9, 6) | not null, between -180 and 180                         |
| isActive   | BOOLEAN       | not null, default `true`                               |

- `regionId` is unique because each region has exactly one supply hub.

#### Node Table (`node`)

One row per database node, which is either a store or a supply hub. Every synced row records the node that wrote it in `originNodeId`. The main point of this table is to have a table for the `originNodeId` field in other tables to point to. The public key and key revoked information is shared between both stores and supply hubs, so it can live in this table too.

| Field Data   | Data Type   | Constraints                           |
| :----------- | :---------- | :------------------------------------ |
| id           | UUID        | PK                                    |
| storeId      | UUID        | FK → `store.id`, nullable, unique     |
| supplyHubId  | UUID        | FK → `supplyHub.id`, nullable, unique |
| publicKey    | TEXT        | not null                              |
| keyRevokedAt | TIMESTAMPTZ | nullable                              |

- `CHECK (num_nonnulls(storeId, supplyHubId) = 1)`: each node is either a store or a supply hub, but not both.
- `publicKey` is used to check the signature on each batch of changes the node sends. Since it is a public key, it does not need to be encrypted.
- `keyRevokedAt` is set when a super_admin revokes the key of a lost or hacked node. Batches signed by a revoked key are rejected.
- Each change is also signed by the node that made it (see `syncOutbox.signature`). A relay node passes changes on with their original signatures, so a relay cannot make a change look like it came from another node.
- Login tokens (JWTs) are also signed with the private key of the node that issues them. The token's key ID (`kid`) is the node's `id`, so any node can verify it with that node's `publicKey`. Revoking a node's key also invalidates every token it issued. Since tokens use the node keys, no separate key table is needed.

### Drinks and Preferences

#### Ingredient Table (`ingredient`)

| Field Data     | Data Type      | Constraints                                         |
| :------------- | :------------- | :-------------------------------------------------- |
| id             | UUID           | PK                                                  |
| name           | VARCHAR(100)   | not null, unique                                    |
| category       | VARCHAR(10)    | not null, one of `soda`, `syrup`, `cream`, `add_in` |
| unit           | VARCHAR(32)    | not null                                            |
| thresholdLevel | NUMERIC(10, 2) | not null, `>= 0`                                    |
| allergens      | TEXT           | nullable (null when the ingredient has none)        |
| isActive       | BOOLEAN        | not null, default `true`                            |
| createdAt      | TIMESTAMPTZ    | not null, default `now()`                           |

- `createdAt` was added so name conflicts between ingredients created on different nodes can be resolved (see Unique fields on global tables).
- `thresholdLevel` is the default low stock level, in the ingredient's `unit`. It is copied to `inventory.thresholdLevel` when a store or supply hub first stocks the ingredient, and each store can change its own copy afterward.
- `allergens` lists the allergens the ingredient contains (e.g., "dairy, tree nuts"). A drink's allergens are the allergens of its ingredients, so they are always correct for custom and AI-generated drinks and never stored on `drink`.

#### Ingredient Flavor Tag Table (`ingredientFlavorTag`)

Stores each ingredient's flavor profile for the AI Recommendation Module, one row per tag.

| Field Data   | Data Type   | Constraints                                                      |
| :----------- | :---------- | :--------------------------------------------------------------- |
| id           | UUID        | PK                                                               |
| ingredientId | UUID        | FK → `ingredient.id`, not null, `ON DELETE CASCADE`              |
| tagType      | VARCHAR(16) | not null, one of `flavor`, `pairs_with_syrup`, `pairs_with_soda` |
| tag          | VARCHAR(32) | not null, lowercase                                              |

- Unique: `(ingredientId, tagType, tag)`
- `flavor` tags say what the ingredient tastes like. `pairs_with_syrup` and `pairs_with_soda` tags say which syrup and soda flavors it goes well with. These replace the `type` and `best-match-*` columns of `Sodas.csv`, `Syrups.csv`, and `AddIns.csv`.
- Tags are looked up by `ingredientId`, so renaming an ingredient does not break its flavor profile.
- Rows use deterministic IDs (see Conventions). A tag is changed by deleting the row and adding a new one.

#### Preference Table (`preference`)

| Field Data     | Data Type  | Constraints                        |
| :------------- | :--------- | :--------------------------------- |
| id             | UUID       | PK                                 |
| userId         | UUID       | FK → `userTable.id`, not null      |
| ingredientId   | UUID       | FK → `ingredient.id`, not null     |
| preferenceType | VARCHAR(7) | not null, one of `like`, `dislike` |

- Unique: `(userId, ingredientId)`

#### Drink Table (`drink`)

| Field Data      | Data Type      | Constraints                                         |
| :-------------- | :------------- | :-------------------------------------------------- |
| id              | UUID           | PK                                                  |
| name            | VARCHAR(100)   | not null                                            |
| source          | VARCHAR(12)    | not null, one of `menu`, `manual`, `ai_generated`   |
| createdByUserId | UUID           | FK → `userTable.id`, nullable                       |
| size            | VARCHAR(6)     | not null, one of `small`, `medium`, `large`         |
| iceLevel        | VARCHAR(6)     | not null, one of `none`, `light`, `medium`, `heavy` |
| basePrice       | NUMERIC(10, 2) | not null, `>= 0`                                    |
| isActive        | BOOLEAN        | not null, default `true`                            |
| createdAt       | TIMESTAMPTZ    | not null, default `now()`                           |

- `CHECK (source <> 'menu' OR createdByUserId IS NULL)`: menu drinks have no creator.
- Drinks are never edited after they are created. Editing a drink creates a new `drink` row and sets `isActive = false` on the old one. If the user had favorited the old drink, that favorite is deleted and a new one is created for the new drink, since `favoriteDrink` IDs are built from `drinkId` (see Deterministic IDs). A node cannot tell whether a drink was ordered, since orders at other stores are not on that node, so copying on every edit is the only way to keep ordered drinks unchanged.

#### Drink Ingredient Table (`drinkIngredient`)

| Field Data   | Data Type      | Constraints                                    |
| :----------- | :------------- | :--------------------------------------------- |
| id           | UUID           | PK                                             |
| drinkId      | UUID           | FK → `drink.id`, not null, `ON DELETE CASCADE` |
| ingredientId | UUID           | FK → `ingredient.id`, not null                 |
| amount       | NUMERIC(10, 2) | not null, `> 0`                                |

- Unique: `(drinkId, ingredientId)`
- `ingredientId` uses `RESTRICT` so that removing an ingredient can never change the recipe of a drink that was already ordered. Ingredients are deactivated instead.

#### Favorite Drink Table (`favoriteDrink`)

| Field Data | Data Type   | Constraints                   |
| :--------- | :---------- | :---------------------------- |
| id         | UUID        | PK                            |
| userId     | UUID        | FK → `userTable.id`, not null |
| drinkId    | UUID        | FK → `drink.id`, not null     |
| createdAt  | TIMESTAMPTZ | not null, default `now()`     |

- Unique: `(userId, drinkId)`

#### Rating Table (`rating`)

| Field Data | Data Type   | Constraints                                                            |
| :--------- | :---------- | :--------------------------------------------------------------------- |
| id         | UUID        | PK                                                                     |
| userId     | UUID        | FK → `userTable.id`, not null                                          |
| drinkId    | UUID        | FK → `drink.id`, not null                                              |
| orderId    | UUID        | not null, references `orderTable.id` (no database FK, see Conventions) |
| rating     | SMALLINT    | not null, between 0 and 5                                              |
| comment    | TEXT        | nullable                                                               |
| createdAt  | TIMESTAMPTZ | not null, default `now()`                                              |

- Unique: `(userId, drinkId)`
- The application checks that the order belongs to `userId` and contains `drinkId` before a rating is saved.

### Orders and Payments

#### Order Table (`orderTable`)

Like `userTable`, this table is named `orderTable` because `order` is a reserved word in PostgreSQL.

| Field Data         | Data Type      | Constraints                                                                                                     |
| :----------------- | :------------- | :-------------------------------------------------------------------------------------------------------------- |
| id                 | UUID           | PK                                                                                                              |
| userId             | UUID           | FK → `userTable.id`, nullable                                                                                   |
| storeId            | UUID           | FK → `store.id`, not null                                                                                       |
| status             | VARCHAR(16)    | not null, one of `scheduled`, `waiting_to_start`, `in_progress`, `ready`, `picked_up`, `thrown_out`, `canceled` |
| startMethod        | VARCHAR(14)    | not null, one of `start_button`, `scheduled_time`, `geolocation`                                                |
| scheduledReadyTime | TIMESTAMPTZ    | nullable                                                                                                        |
| pickupCode         | VARCHAR(8)     | not null                                                                                                        |
| coolerId           | UUID           | FK → `pickupCooler.id`, nullable                                                                                |
| taxAmount          | NUMERIC(10, 2) | not null, `>= 0`, default `0`                                                                                   |
| totalPrice         | NUMERIC(10, 2) | not null, `>= 0`                                                                                                |
| originalOrderId    | UUID           | FK → `orderTable.id`, nullable                                                                                  |
| createdAt          | TIMESTAMPTZ    | not null, default `now()`                                                                                       |
| startedAt          | TIMESTAMPTZ    | nullable                                                                                                        |
| readyAt            | TIMESTAMPTZ    | nullable                                                                                                        |
| pickedUpAt         | TIMESTAMPTZ    | nullable                                                                                                        |

- `CHECK ((startMethod = 'scheduled_time') = (scheduledReadyTime IS NOT NULL))`
- `CHECK (taxAmount <= totalPrice)`: `totalPrice` is the final amount the customer pays, including `taxAmount`. The subtotal shown at checkout is `totalPrice - taxAmount`.
- `CHECK (originalOrderId <> id)`
- `CHECK (startedAt IS NULL OR startedAt >= createdAt)`, `CHECK (readyAt IS NULL OR readyAt >= startedAt)`, `CHECK (pickedUpAt IS NULL OR pickedUpAt >= readyAt)`
- The timestamps match `status`:
  - `CHECK ((startedAt IS NOT NULL) = (status IN ('in_progress', 'ready', 'picked_up', 'thrown_out')))`
  - `CHECK ((readyAt IS NOT NULL) = (status IN ('ready', 'picked_up', 'thrown_out')))`
  - `CHECK ((pickedUpAt IS NOT NULL) = (status = 'picked_up'))`
  - Together with the checks above, these also mean `readyAt` cannot be set without `startedAt`, and `pickedUpAt` cannot be set without `readyAt`.
- `CHECK (originalOrderId IS NULL OR totalPrice = 0)`: a free remake costs nothing.
- `CHECK (coolerId IS NULL OR status IN ('ready', 'picked_up', 'thrown_out'))`: an order is only placed in a cooler once it is ready.
- Partial unique index on `(storeId, pickupCode)` where `status` is not `picked_up`, `thrown_out`, or `canceled`. This lets pickup codes stay short and be reused once an order is finished.
- `coolerId` also has a composite foreign key `(storeId, coolerId) → pickupCooler (storeId, id)`, so an order can only be placed in a cooler at its own store. Django foreign keys only cover one column, so this constraint is added with a raw SQL migration. It is declared `DEFERRABLE INITIALLY DEFERRED` like every other foreign key (see Sync order), since raw SQL does not get Django's default.
- Unique: `(storeId, id)`, which is needed as the target of the composite foreign key from `pickupCooler`.
- Orders are never deleted; they are canceled instead (see Conventions). The `ON DELETE CASCADE` on `orderItem` and `qrCode` only marks them as part of the order.
- `coolerId` is the cooler the order was placed in and is kept after pickup as history. `pickupCooler.currentOrderId` is the order in the cooler right now. The application sets both in the same transaction.

#### Order Item Table (`orderItem`)

| Field Data | Data Type      | Constraints                                         |
| :--------- | :------------- | :-------------------------------------------------- |
| id         | UUID           | PK                                                  |
| orderId    | UUID           | FK → `orderTable.id`, not null, `ON DELETE CASCADE` |
| drinkId    | UUID           | FK → `drink.id`, not null                           |
| quantity   | SMALLINT       | not null, `> 0`                                     |
| unitPrice  | NUMERIC(10, 2) | not null, `>= 0`                                    |

#### Payment Table (`payment`)

| Field Data         | Data Type      | Constraints                                                  |
| :----------------- | :------------- | :----------------------------------------------------------- |
| id                 | UUID           | PK                                                           |
| orderId            | UUID           | FK → `orderTable.id`, not null                               |
| userId             | UUID           | FK → `userTable.id`, nullable                                |
| amount             | NUMERIC(10, 2) | not null, `> 0`                                              |
| paymentMethod      | VARCHAR(14)    | not null, one of `card`, `loyalty_points`                    |
| processorPaymentId | VARCHAR(255)   | nullable, unique                                             |
| paymentStatus      | VARCHAR(10)    | not null, one of `queued`, `pending`, `successful`, `failed` |
| createdAt          | TIMESTAMPTZ    | not null, default `now()`                                    |

- Loyalty points are not currently added, but the field `paymentMethod` allows for them in the future.
- `CHECK (paymentMethod = 'card' OR processorPaymentId IS NULL)`: loyalty point payments never have a processor ID.
- `CHECK (paymentMethod <> 'card' OR paymentStatus IN ('queued', 'failed') OR processorPaymentId IS NOT NULL)`: card payments only have a null ID while `queued`, since the processor has not been contacted yet, or once `failed`, since a payment can fail before the processor returns an ID (e.g., a network error).
- `id` is sent to the processor (Stripe) as the idempotency key. A queued payment that is retried after an outage is therefore never charged twice.
- No card numbers or other card data are stored; only the processor's payment ID.

#### Refund Table (`refund`)

| Field Data        | Data Type      | Constraints                                                               |
| :---------------- | :------------- | :------------------------------------------------------------------------ |
| id                | UUID           | PK                                                                        |
| paymentId         | UUID           | FK → `payment.id`, not null                                               |
| supportTicketId   | UUID           | nullable, references `supportTicket.id` (no database FK, see Conventions) |
| amount            | NUMERIC(10, 2) | not null, `> 0`                                                           |
| status            | VARCHAR(9)     | not null, one of `requested`, `approved`, `denied`, `completed`           |
| processorRefundId | VARCHAR(255)   | nullable, unique                                                          |
| createdAt         | TIMESTAMPTZ    | not null, default `now()`                                                 |
| completedAt       | TIMESTAMPTZ    | nullable                                                                  |

- `CHECK ((status = 'completed') = (completedAt IS NOT NULL))`
- `processorRefundId` is the processor's (Stripe's) ID for the refund, used to match refunds with the processor's records. It is set when a card refund is sent.
- `supportTicketId` is the `refund_request` ticket the refund came from, if any. It has no database constraint because the ticket may be stored at a different store than the payment.
- The application checks that the total of a payment's non-denied refunds does not exceed the payment's `amount`, and that the order's `startedAt` is null.

#### Revenue Table (`revenue`)

| Field Data    | Data Type      | Constraints                                                        |
| :------------ | :------------- | :----------------------------------------------------------------- |
| id            | UUID           | PK                                                                 |
| storeId       | UUID           | FK → `store.id`, not null                                          |
| date          | DATE           | not null                                                           |
| grossAmount   | NUMERIC(12, 2) | not null, `>= 0`                                                   |
| refundAmount  | NUMERIC(12, 2) | not null, `>= 0`                                                   |
| expenseAmount | NUMERIC(12, 2) | not null, `>= 0`                                                   |
| netAmount     | NUMERIC(12, 2) | generated: `grossAmount - refundAmount - expenseAmount` (`STORED`) |
| createdAt     | TIMESTAMPTZ    | not null, default `now()`                                          |

- Unique: `(storeId, date)`
- Revenue totals use `NUMERIC(12, 2)` since daily totals can be larger than a single payment. `netAmount` may be negative.
- `date` is the store's local date (using `store.timeZone`), not the UTC date, so each day's revenue matches the store's business day.

#### Store Expense Table (`storeExpense`)

| Field Data  | Data Type      | Constraints                                    |
| :---------- | :------------- | :--------------------------------------------- |
| id          | UUID           | PK                                             |
| storeId     | UUID           | FK → `store.id`, not null                      |
| category    | VARCHAR(8)     | not null, one of `supplies`, `repair`, `other` |
| amount      | NUMERIC(10, 2) | not null                                       |
| description | TEXT           | not null                                       |
| date        | DATE           | not null                                       |
| createdAt   | TIMESTAMPTZ    | not null, default `now()`                      |

- `date` is the store's local date, like `revenue.date`.

### Pickup

#### Pickup Cooler Table (`pickupCooler`)

| Field Data     | Data Type   | Constraints                                          |
| :------------- | :---------- | :--------------------------------------------------- |
| id             | UUID        | PK                                                   |
| storeId        | UUID        | FK → `store.id`, not null                            |
| coolerNumber   | SMALLINT    | not null, `> 0`                                      |
| status         | VARCHAR(14) | not null, one of `empty`, `in_use`, `out_of_service` |
| currentOrderId | UUID        | FK → `orderTable.id`, nullable, unique               |
| occupiedSince  | TIMESTAMPTZ | nullable                                             |
| isActive       | BOOLEAN     | not null, default `true`                             |

- Unique: `(storeId, coolerNumber)`
- Unique: `(storeId, id)`, which is needed as the target of the composite foreign key from `orderTable`.
- `CHECK ((status = 'in_use') = (currentOrderId IS NOT NULL))` and `CHECK ((currentOrderId IS NULL) = (occupiedSince IS NULL))`
- `coolerNumber` was added so the customer and staff can tell which physical cooler holds the order.
- `currentOrderId` keeps `RESTRICT`, since `SET NULL` would break the `CHECK` on `status`. It is cleared by the application when the order is picked up or thrown out. It and `orderTable.coolerId` reference each other, which is allowed by the deferred foreign keys (see Conventions).
- `currentOrderId` also has a composite foreign key `(storeId, currentOrderId) → orderTable (storeId, id)`, so a cooler can only hold an order from its own store. Like the one on `orderTable.coolerId`, it is added with a raw SQL migration and declared `DEFERRABLE INITIALLY DEFERRED`.
- `isActive` was added so a cooler that is removed can be deactivated instead of deleted, like other deactivated rows (see Conventions). `out_of_service` is only for a cooler that is temporarily unusable.

#### QR Code Table (`qrCode`)

| Field Data     | Data Type   | Constraints                                                 |
| :------------- | :---------- | :---------------------------------------------------------- |
| id             | UUID        | PK                                                          |
| orderId        | UUID        | FK → `orderTable.id`, not null, unique, `ON DELETE CASCADE` |
| qrCodeData     | TEXT        | not null                                                    |
| usedAt         | TIMESTAMPTZ | nullable                                                    |
| expirationTime | TIMESTAMPTZ | not null                                                    |

- `orderId` is unique because each order has exactly one QR code.

### Inventory and Supply

#### Inventory Table (`inventory`)

| Field Data     | Data Type      | Constraints                                               |
| :------------- | :------------- | :-------------------------------------------------------- |
| id             | UUID           | PK                                                        |
| ingredientId   | UUID           | FK → `ingredient.id`, not null                            |
| storeId        | UUID           | FK → `store.id`, nullable                                 |
| supplyHubId    | UUID           | FK → `supplyHub.id`, nullable                             |
| quantity       | NUMERIC(10, 2) | not null, default `0`                                     |
| thresholdLevel | NUMERIC(10, 2) | not null, `>= 0`                                          |
| lastUpdated    | TIMESTAMPTZ    | not null, default `now()` (time of the last stock change) |

- `CHECK (num_nonnulls(storeId, supplyHubId) = 1)`: each entry belongs to either a store or a supply hub, but not both.
- Partial unique indexes on `(storeId, ingredientId)` where `storeId IS NOT NULL` and on `(supplyHubId, ingredientId)` where `supplyHubId IS NOT NULL`. A plain unique constraint would not work because PostgreSQL treats nulls as distinct.
- `quantity` is a local cache of the sum of the row's `inventoryUsage` entries. Each node recomputes it as entries arrive, and it is left out of sync payloads. If it were synced, last-write-wins would throw away changes made at the same time on another node.
- `quantity` has no `>= 0` check. Since entries are merged from several nodes, it may briefly go negative before a late restock entry arrives. Rejecting the merge would lose data.
- `lastUpdated` is the time of the last stock change (the newest `inventoryUsage` entry). It is different from the sync field `updatedAt`, which also changes when `thresholdLevel` is edited. Like `quantity`, it is recomputed on each node and left out of sync payloads.

#### Inventory Usage Table (`inventoryUsage`)

| Field Data   | Data Type      | Constraints                                                                               |
| :----------- | :------------- | :---------------------------------------------------------------------------------------- |
| id           | UUID           | PK                                                                                        |
| inventoryId  | UUID           | FK → `inventory.id`, not null                                                             |
| orderId      | UUID           | FK → `orderTable.id`, nullable                                                            |
| shipmentId   | UUID           | FK → `shipment.id`, nullable                                                              |
| changeAmount | NUMERIC(10, 2) | not null, `<> 0`                                                                          |
| reason       | VARCHAR(12)    | not null, one of `order`, `shipment_in`, `shipment_out`, `restock`, `waste`, `correction` |
| createdAt    | TIMESTAMPTZ    | not null, default `now()`                                                                 |

- `CHECK ((reason = 'order') = (orderId IS NOT NULL))` and `CHECK ((reason IN ('shipment_in', 'shipment_out')) = (shipmentId IS NOT NULL))`
- `CHECK (reason NOT IN ('order', 'shipment_out', 'waste') OR changeAmount < 0)` and `CHECK (reason NOT IN ('shipment_in', 'restock') OR changeAmount > 0)`
- `shipment_out` is stock leaving a supply hub, and `shipment_in` is the same stock arriving at a store. `restock` is stock added any other way.
- `shipmentId` was added so stock changes can be traced to the shipment they came from.

#### Shipment Table (`shipment`)

| Field Data        | Data Type    | Constraints                                                       |
| :---------------- | :----------- | :---------------------------------------------------------------- |
| id                | UUID         | PK                                                                |
| supplyHubId       | UUID         | FK → `supplyHub.id`, nullable                                     |
| localSupplierName | VARCHAR(100) | nullable                                                          |
| storeId           | UUID         | FK → `store.id`, not null                                         |
| status            | VARCHAR(10)  | not null, one of `planned`, `in_transit`, `delivered`, `canceled` |
| scheduledDate     | DATE         | not null                                                          |
| deliveredAt       | TIMESTAMPTZ  | nullable                                                          |
| createdAt         | TIMESTAMPTZ  | not null, default `now()`                                         |

- `CHECK ((status = 'delivered') = (deliveredAt IS NOT NULL))`
- `CHECK (num_nonnulls(supplyHubId, localSupplierName) = 1)`: a shipment comes from either a supply hub or a local supplier.
- `localSupplierName` was added so logistics managers can order from local suppliers when a supply hub cannot cover a store (UC-31). Only shipments from a supply hub create `shipment_out` entries.
- When a shipment is delivered, the store records `shipment_in` entries in `inventoryUsage` for each `shipmentItem`.
- Shipments use the shipment sync tier (see Conventions), so a shipment from a hub in another region is held in both the hub's region and the store's region. The hub's `shipment_out` entries are held in the hub's region and the store's `shipment_in` entries are held in the store's region. Both regions hold the shipment, so `inventoryUsage.shipmentId` can still be a database foreign key.
- Changes between regions are passed along by relay nodes (the supply hubs). A change can take longer than 5 seconds to reach the other region.

#### Shipment Item Table (`shipmentItem`)

| Field Data   | Data Type      | Constraints                                       |
| :----------- | :------------- | :------------------------------------------------ |
| id           | UUID           | PK                                                |
| shipmentId   | UUID           | FK → `shipment.id`, not null, `ON DELETE CASCADE` |
| ingredientId | UUID           | FK → `ingredient.id`, not null                    |
| quantity     | NUMERIC(10, 2) | not null, `> 0`                                   |

- Unique: `(shipmentId, ingredientId)`
- Held by the same nodes as its shipment (see `shipment`).

#### Supply Forecast Table (`supplyForecast`)

| Field Data        | Data Type      | Constraints                                         |
| :---------------- | :------------- | :-------------------------------------------------- |
| id                | UUID           | PK                                                  |
| storeId           | UUID           | FK → `store.id`, not null                           |
| ingredientId      | UUID           | FK → `ingredient.id`, not null                      |
| csvImportId       | UUID           | FK → `csvImport.id`, nullable, `ON DELETE SET NULL` |
| date              | DATE           | not null                                            |
| predictedQuantity | NUMERIC(10, 2) | not null, `>= 0`                                    |
| lowerBound        | NUMERIC(10, 2) | not null                                            |
| upperBound        | NUMERIC(10, 2) | not null                                            |
| modelType         | VARCHAR(7)     | not null, one of `prophet`, `sarima`                |
| createdAt         | TIMESTAMPTZ    | not null, default `now()`                           |

- Unique: `(storeId, ingredientId, date, createdAt)`. Every row from one forecast run shares the same `createdAt`, so this keeps the triple unique within each run.
- `CHECK (lowerBound <= predictedQuantity AND predictedQuantity <= upperBound)`

#### Supply Schedule Table (`supplySchedule`)

| Field Data      | Data Type      | Constraints                                               |
| :-------------- | :------------- | :-------------------------------------------------------- |
| id              | UUID           | PK                                                        |
| supplyHubId     | UUID           | FK → `supplyHub.id`, not null                             |
| storeId         | UUID           | FK → `store.id`, not null                                 |
| ingredientId    | UUID           | FK → `ingredient.id`, not null                            |
| quantity        | NUMERIC(10, 2) | not null, `> 0`                                           |
| frequency       | VARCHAR(8)     | not null, one of `daily`, `weekly`, `biweekly`, `monthly` |
| startDate       | DATE           | not null                                                  |
| createdByUserId | UUID           | FK → `userTable.id`, nullable                             |

- Unique: `(storeId, ingredientId)`: a store has at most one schedule per ingredient. A schedule that ends is deleted, which works with its deterministic ID and tombstones (see Conventions). A new schedule for the same pair reuses the same `id`.
- `startDate` was added so the delivery dates can be calculated from `frequency`.

#### Supply Usage Record Table (`supplyUsageRecord`)

One row per store, ingredient, and day of supply usage history imported by `ImportSupplyUsageCSV()`.

| Field Data   | Data Type      | Constraints                    |
| :----------- | :------------- | :----------------------------- |
| id           | UUID           | PK                             |
| csvImportId  | UUID           | FK → `csvImport.id`, not null  |
| storeId      | UUID           | FK → `store.id`, not null      |
| ingredientId | UUID           | FK → `ingredient.id`, not null |
| date         | DATE           | not null                       |
| quantityUsed | NUMERIC(10, 2) | not null, `>= 0`               |

- Unique: `(storeId, ingredientId, date)`. When a later import contains the same store, ingredient, and date, the existing row's `quantityUsed` and `csvImportId` are updated, so the newest import's value is used.
- Rows use deterministic IDs built from `(storeId, ingredientId, date)` (see Conventions).
- `csvImportId` is the import that last set the row. It keeps `RESTRICT`, so imports with rows here are never deleted.
- `date` is the store's local date, like `revenue.date`.
- The unique constraint's index also serves `RunSupplyForecast()`, which reads each series by store and ingredient.

### Machines and Maintenance

#### Machine Table (`machine`)

| Field Data           | Data Type   | Constraints                                                                                                     |
| :-----------------   | :---------- | :-------------------------------------------------------------------------------------------------------------- |
| id                   | UUID        | PK                                                                                                              |
| storeId              | UUID        | FK → `store.id`, not null                                                                                       |
| machineType          | VARCHAR(64) | not null                                                                                                        |
| status               | VARCHAR(16) | not null, one of `normal`, `repair_start`, `repair_end`, `warning`, `error`, `out_of_order`, `schedule_service` |
| statusRecordedAt     | TIMESTAMPTZ | not null                                                                                                        |
| isShutDown           | BOOLEAN     | not null, default `false`                                                                                       |
| serviceDueBy         | TIMESTAMPTZ | nullable                                                                                                        |
| lastServicedAt       | TIMESTAMPTZ | nullable (null until the first service)                                                                         |
| operationalSince     | DATE        | not null                                                                                                        |
| statusTimerStartedAt | TIMESTAMPTZ | nullable                                                                                                        |
| maxWarningDuration   | INTERVAL    | not null, `> 0`, default 3 months                                                                               |
| maxErrorDuration     | INTERVAL    | not null, `> 0`, default 7 days                                                                                 |
| maxServiceInterval   | INTERVAL    | not null, `> 0`, default 6 months                                                                               |
| isActive             | BOOLEAN     | not null, default `true`                                                                                        |

- `isActive` was added so a machine can be retired. Machines can never be deleted, since `machineStatusLog` is append-only and references them.
- The `warningStartedAt` row has been changed from the High Level Design to `statusTimerStartedAt`, since a warning is not the only status that needs to be tracked. If a warning is escalated to an error, this field can track both without having to be reset or without another row in the table.
- The `statusTimerStartedAt` should be reset to null when the status changes from a warning or an error to `repair_start`, since a repair beginning stops the clock for when the machine needs servicing.
- `INTERVAL` is used for the three durations so they can be added directly to timestamps (e.g., `statusTimerStartedAt + maxWarningDuration`).

#### Maintenance Schedule Table (`maintenanceSchedule`)

| Field Data       | Data Type   | Constraints                   |
| :--------------- | :---------- | :---------------------------- |
| id               | UUID        | PK                            |
| machineId        | UUID        | FK → `machine.id`, not null   |
| assignedToUserId | UUID        | FK → `userTable.id`, nullable |
| scheduledDate    | DATE        | not null                      |
| completedAt      | TIMESTAMPTZ | nullable                      |
| canceledAt       | TIMESTAMPTZ | nullable                      |
| notes            | TEXT        | nullable                      |

- `CHECK (completedAt IS NULL OR canceledAt IS NULL)`: a service is either completed or canceled, not both.
- `canceledAt` was added so a scheduled service can be canceled without deleting the row.
- When `assignedToUserId` is not null, the application checks that the user has the `repair_staff` role and is assigned to the machine's store. A null `assignedToUserId` means the service has not been assigned yet.

#### Machine Status Log Table (`machineStatusLog`)

| Field Data      | Data Type   | Constraints                                                                  |
| :-------------- | :---------- | :--------------------------------------------------------------------------- |
| id              | UUID        | PK                                                                           |
| machineId       | UUID        | FK → `machine.id`, not null                                                  |
| previousStatus  | VARCHAR(16) | nullable (null for a machine's first entry), same values as `machine.status` |
| newStatus       | VARCHAR(16) | not null, same values as `machine.status`                                    |
| changedByUserId | UUID        | FK → `userTable.id`, nullable                                                |
| source          | VARCHAR(13) | not null, one of `machine`, `repair_staff`, `csv_import`, `auto_shutdown`    |
| csvImportId     | UUID        | nullable, references `csvImport.id` (no database FK, see Conventions)        |
| createdAt       | TIMESTAMPTZ | not null, default `now()`                                                    |

- `CHECK ((source = 'csv_import') = (csvImportId IS NOT NULL))`
- `CHECK (source <> 'repair_staff' OR changedByUserId IS NOT NULL)`
- Append-only (see Conventions), so its foreign keys keep `RESTRICT`.
- `csvImportId` has no database constraint because `csvImport` is regional, while this table is store-local. A repair_staff member covering stores in two regions uploads one import, which is stored only in the region of the node it was uploaded at, so stores in the other region would not have the row. The application checks that the import exists when the log entry is written, and `csvImport` rows are never deleted, so the reference stays valid.

### Support and Notifications

#### Support Ticket Table (`supportTicket`)

| Field Data       | Data Type   | Constraints                                                               |
| :--------------- | :---------- | :------------------------------------------------------------------------ |
| id               | UUID        | PK                                                                        |
| userId           | UUID        | FK → `userTable.id`, nullable                                             |
| storeId          | UUID        | FK → `store.id`, nullable                                                 |
| orderId          | UUID        | nullable, references `orderTable.id` (no database FK, see Conventions)    |
| ratingId         | UUID        | FK → `rating.id`, nullable, unique, `ON DELETE SET NULL`                  |
| type             | VARCHAR(14) | not null, one of `complaint`, `refund_request`, `remake_request`, `other` |
| status           | VARCHAR(9)  | not null, one of `open`, `escalated`, `resolved`                          |
| resolvedByUserId | UUID        | FK → `userTable.id`, nullable                                             |
| createdAt        | TIMESTAMPTZ | not null, default `now()`                                                 |
| resolvedAt       | TIMESTAMPTZ | nullable                                                                  |

- `CHECK ((status = 'resolved') = (resolvedAt IS NOT NULL))`. `resolvedAt` is set whenever a ticket becomes `resolved`, including tickets resolved automatically.
- `CHECK (status = 'resolved' OR resolvedByUserId IS NULL)`: only resolved tickets have a resolver.
- A resolved ticket with a null `resolvedByUserId` was resolved automatically by the system (e.g., a remake created by `RequestRemake()`), since no staff member had to act on it. Tickets resolved by staff record who resolved them.
- `ratingId` is unique because a low rating opens at most one ticket.
- `orderId` has no database constraint because a ticket can be opened at a different store than the one that owns the order. The application checks that the order exists and belongs to `userId` when the ticket is created.
- `resolvedByUserId` keeps `RESTRICT`, since `SET NULL` would make a ticket resolved by staff look like it was resolved automatically.
- `resolvedAt` was added to match `appeal`, so the time to resolve a ticket can be measured.

#### Chat Message Table (`chatMessage`)

| Field Data   | Data Type   | Constraints                                            |
| :----------- | :---------- | :----------------------------------------------------- |
| id           | UUID        | PK                                                     |
| ticketId     | UUID        | FK → `supportTicket.id`, not null, `ON DELETE CASCADE` |
| sender       | VARCHAR(5)  | not null, one of `user`, `ai`, `staff`                 |
| senderUserId | UUID        | FK → `userTable.id`, nullable                          |
| message      | TEXT        | not null                                               |
| createdAt    | TIMESTAMPTZ | not null, default `now()`                              |

- `CHECK ((sender = 'staff') = (senderUserId IS NOT NULL))`: staff messages record which staff member sent them. The user's own messages do not need it, since the ticket already has `userId`.
- `senderUserId` keeps `RESTRICT`, since `SET NULL` would break the `CHECK` above.

#### Appeal Table (`appeal`)

| Field Data        | Data Type   | Constraints                                                                                                     |
| :---------------- | :---------- | :-------------------------------------------------------------------------------------------------------------- |
| id                | UUID        | PK                                                                                                              |
| submittedByUserId | UUID        | FK → `userTable.id`, not null                                                                                   |
| storeId           | UUID        | FK → `store.id`, not null                                                                                       |
| targetUserId      | UUID        | FK → `userTable.id`, nullable                                                                                   |
| requestedAction   | VARCHAR(16) | not null, one of `freeze_account`, `unfreeze_account`, `change_role`, `edit_account`, `delete_account`, `other` |
| reason            | TEXT        | not null                                                                                                        |
| status            | VARCHAR(8)  | not null, one of `open`, `approved`, `denied`                                                                   |
| reviewedByUserId  | UUID        | FK → `userTable.id`, nullable                                                                                   |
| reviewNotes       | TEXT        | nullable                                                                                                        |
| createdAt         | TIMESTAMPTZ | not null, default `now()`                                                                                       |
| resolvedAt        | TIMESTAMPTZ | nullable                                                                                                        |

- `CHECK ((status = 'open') = (resolvedAt IS NULL))` and `CHECK (status = 'open' OR reviewedByUserId IS NOT NULL)`
- The application checks that `submittedByUserId` is an `admin` and `reviewedByUserId` is a `super_admin`.
- `requestedAction` covers the actions named in the High Level Design (freezing an account and changing a role), plus unfreezing and deleting an account, so appeals can be filtered by action. Anything else uses `other` and is described in `reason`.

#### Notification Table (`notification`)

| Field Data  | Data Type   | Constraints                                                                                                |
| :---------- | :---------- | :--------------------------------------------------------------------------------------------------------- |
| id          | UUID        | PK                                                                                                         |
| userId      | UUID        | FK → `userTable.id`, nullable                                                                              |
| storeId     | UUID        | FK → `store.id`, nullable                                                                                  |
| orderId     | UUID        | FK → `orderTable.id`, nullable                                                                             |
| inventoryId | UUID        | FK → `inventory.id`, nullable                                                                              |
| machineId   | UUID        | FK → `machine.id`, nullable                                                                                |
| qrCodeId    | UUID        | FK → `qrCode.id`, nullable, unique                                                                         |
| message     | TEXT        | not null                                                                                                   |
| type        | VARCHAR(16) | not null, one of `order_update`, `pickup_reminder`, `low_stock`, `machine_warning`, `promotional`, `other` |
| alertKind   | VARCHAR(16) | nullable, one of `warning_expiring`, `service_upcoming`, `service_overdue`                                 |
| isRead      | BOOLEAN     | not null, default `false`                                                                                  |
| createdAt   | TIMESTAMPTZ | not null, default `now()`                                                                                  |

- `timestamp` from the High Level Design is renamed to `createdAt`, since `timestamp` is a SQL type name and every other table uses `createdAt`.
- `qrCodeId` is unique because a QR code is sent in at most one notification.
- `userId` can be null, since users without an account need to be able to get notifications when their order is ready. These notifications are found by `orderId`.
- `CHECK (userId IS NOT NULL OR orderId IS NOT NULL)`: a notification with no user must be about an order, or nobody could ever read it.
- `CHECK (alertKind IS NULL OR type = 'machine_warning')`: `alertKind` is which machine alert was sent (warning time running out, upcoming service, or overdue service), so `SendMaintenanceAlerts()` can skip repeats of the same kind for the same machine.
- A low stock notification can list several ingredients. They are stored in `notificationIngredient`, so `CheckForecastedShortages()` can tell which ingredients were already reported.

#### Notification Ingredient Table (`notificationIngredient`)

| Field Data     | Data Type | Constraints                                           |
| :------------- | :-------- | :---------------------------------------------------- |
| id             | UUID      | PK                                                    |
| notificationId | UUID      | FK → `notification.id`, not null, `ON DELETE CASCADE` |
| ingredientId   | UUID      | FK → `ingredient.id`, not null                        |

- Unique: `(notificationId, ingredientId)`
- One row for each ingredient a low stock notification is about. A notification about a single ingredient at a store can still use `notification.inventoryId` instead.

### System

#### CSV Import Table (`csvImport`)

| Field Data       | Data Type    | Constraints                                          |
| :--------------- | :----------- | :--------------------------------------------------- |
| id               | UUID         | PK                                                   |
| uploadedByUserId | UUID         | FK → `userTable.id`, nullable                        |
| importType       | VARCHAR(12)  | not null, one of `maintenance`, `supply_usage`       |
| fileName         | VARCHAR(255) | not null                                             |
| status           | VARCHAR(10)  | not null, one of `validating`, `succeeded`, `failed` |
| errors           | JSONB        | nullable                                             |
| createdAt        | TIMESTAMPTZ  | not null, default `now()`                            |

- `errors` is a JSON array of `{ line, field, message }` objects. It is only displayed back to the user, never queried, so a separate table is not needed.
- `CHECK (status <> 'failed' OR errors IS NOT NULL)`
- `fileName` was added so users can tell their uploads apart.

#### Audit Log Table (`auditLog`)

| Field Data | Data Type   | Constraints                                                                |
| :--------- | :---------- | :------------------------------------------------------------------------- |
| id         | UUID        | PK                                                                         |
| userId     | UUID        | FK → `userTable.id`, nullable (`RESTRICT`, since the table is append-only) |
| storeId    | UUID        | FK → `store.id`, nullable                                                  |
| action     | VARCHAR(64) | not null                                                                   |
| entityType | VARCHAR(64) | not null                                                                   |
| entityId   | UUID        | not null                                                                   |
| details    | JSONB       | nullable                                                                   |
| createdAt  | TIMESTAMPTZ | not null, default `now()`                                                  |

- `entityId` is not a foreign key because it can point to a row in any table.
- `details` never contains personal data. Changes to personal fields (`email` and any other encrypted field) are logged by field name only, not by value. Since the table is append-only, anything stored here could never be removed when an account is deleted.
- Index on `(entityType, entityId)` to find the history of one record.
- Append-only (see Conventions).

#### Sync Outbox Table (`syncOutbox`)

| Field Data   | Data Type   | Constraints                                   |
| :----------- | :---------- | :-------------------------------------------- |
| id           | UUID        | PK                                            |
| sequence     | BIGINT      | not null, unique, generated as identity       |
| entityType   | VARCHAR(64) | not null                                      |
| entityId     | UUID        | not null                                      |
| operation    | VARCHAR(6)  | not null, one of `create`, `update`, `delete` |
| payload      | JSONB       | not null                                      |
| version      | BIGINT      | not null (hybrid logical clock)               |
| originNodeId | UUID        | FK → `node.id`, not null                      |
| signature    | TEXT        | not null                                      |
| createdAt    | TIMESTAMPTZ | not null, default `now()`                     |

- `sequence` is the order in which rows were added to this node's outbox. Each peer's progress is tracked by `sequence` in `syncPeerState`, not by `version`, since relayed changes can have older versions than changes already sent.
- `originNodeId` is the node that made the change. It is this node for local changes, and the original node for changes a relay node passes on to another region.
- `signature` is the origin node's signature over the change (`entityType`, `entityId`, `operation`, `payload`, `version`). The receiver checks it with the origin node's `publicKey`, not the relay's. A relay copies it unchanged.
- There is no sent timestamp. Each change goes to several peers, and one timestamp cannot show which of them have received it, so `syncPeerState` tracks this instead.
- A row is deleted once every peer it is meant for has acknowledged it. A peer that is offline for a long time keeps the rows it has not received.

#### Sync Tombstone Table (`syncTombstone`)

Records deleted rows so late changes to them are ignored (see Tombstones in Conventions).

| Field Data | Data Type   | Constraints                      |
| :--------- | :---------- | :------------------------------- |
| id         | UUID        | PK                               |
| entityType | VARCHAR(64) | not null                         |
| entityId   | UUID        | not null                         |
| version    | BIGINT      | not null (version of the delete) |
| deletedAt  | TIMESTAMPTZ | not null, default `now()`        |

- Unique: `(entityType, entityId)`. If a row is deleted again after being added back, the tombstone's `version` is updated.

#### Sync Peer State Table (`syncPeerState`)

One row per peer this node sends changes to.

| Field Data        | Data Type   | Constraints                      |
| :---------------- | :---------- | :------------------------------- |
| id                | UUID        | PK                               |
| peerNodeId        | UUID        | FK → `node.id`, not null, unique |
| lastAckedSequence | BIGINT      | not null, default `0`            |
| lastContactAt     | TIMESTAMPTZ | nullable                         |

- `lastAckedSequence` is the highest `syncOutbox.sequence` the peer has confirmed receiving. The background worker sends the peer every outbox row after it that the peer should receive, based on the row's sync tier.
- `lastContactAt` shows how long a peer has been unreachable.

### Module functions

#### Notes On Changes

- The original LLD document had a single backend UML diagram depicting the interactions between each module, their functions, and database tables. With the number of database tables and new functions described in this new version of the document, and with the limited practicality and level of detail of an image of a UML diagram, it made more sense to produce backend UMLs of each module individually.
- The HLD described the need for a machine to shut down after a certain amount of time of being in a `warning` state. Rather than have the timer be only applicable to the `warning` status, this timer in the database table now uses a generic timer for any machine status that requires it to be shut down after a certain amount of time.

#### User Management Module


The User Management Module is split into the three services described in the High-Level Design: the User service, the Authentication service, and the Recommendation service. Every function checks the role of the user calling it as well as the store scope they have access to via their login token rather than values the app sends to prevent manipulation of these values or malicious injection. "Admin for the user's store" means the target user's `homeStoreId` is one of the admin's StaffAssignment stores.

![User Management Module](misc/BackendUML/UserManagementModule.png)

##### User service

###### RequestUserInfo

```js
RequestUserInfo(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `UserID`: the id of the user to look up |
| **Permissions** | The user themselves; an admin for the user's store; a super_admin |
| **Behavior** | 1. Searches for the user in the User table <br> 2. Searches for the user's preferences in the Preference table |
| **Returns** | The User (id, decrypted name, username, decrypted email, role, homeStoreId, preferredStoreId, isFrozen, dateJoined, lastLogin) and a list of their Preferences (ingredientId, preferenceType). Never returns `password` or `emailHash`. |
| **Errors** | User not found; caller not permitted |

###### CreateUserAccount

```js
CreateUserAccount(Name : string, Username : string, Password : string, Email : string, Role : string = "account_user", Preferences : Preference[], StoreIDs? : int[], RegionID? : int, AgreementVersion? : string)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `Name`: the name shown on the Account page and in the app header; required for every role, 1 to 150 characters <br> `Username`, `Password`, `Email`; `Role` (defaults to `account_user`); `Preferences`: a list of (ingredientId, preferenceType) pairs <br> `StoreIDs`: the stores a manager, admin, or repair_staff account covers <br> `RegionID`: the region a logistics_manager covers. Which of these each role needs is listed in the staff scope table under `UpdateStaffAssignments()`. <br> `AgreementVersion`: the version of the account agreement the user accepted on the Sign-Up page; required when a person creates their own `account_user`. Left out when staff create an account for someone else, since that person has not seen the agreement yet; they accept it with `AcceptAgreement()` when they first sign in. |
| **Permissions** | Anyone can create an `account_user`. An admin can create a `manager` for their own store; `StoreIDs` defaults to the admin's store and cannot be any other store. Only a super_admin can create other staff roles (logistics_manager, repair_staff, admin, super_admin). |
| **Behavior** | 1. Checks that `Name` is given, the password strength, and that the username and `emailHash` are unique. For a self-created `account_user`, checks that `AgreementVersion` is the current version of the account agreement. <br> 2. Checks `StoreIDs` and `RegionID` against the staff scope table for `Role` <br> 3. Hashes the password (PBKDF2/Argon2), encrypts the name and the email, and stores the email's `emailHash` <br> 4. Creates the User row with `name`, `homeStoreId` and `dateJoined` set. For a staff account with exactly one store, `homeStoreId` is that store; otherwise it is the store where the account was created. When `AgreementVersion` is given, also sets `agreementVersion` and sets `agreementAcceptedAt` to the current time. <br> 5. Adds a Preference row for each preference <br> 6. For staff roles, adds a StaffAssignment row for each store in `StoreIDs`, or sets `regionId` from `RegionID`, and writes an AuditLog entry <br> 7. Calls `SendConfirmationEmail()` |
| **Returns** | The new User, or an error |
| **Errors** | Name missing or too long; username or email already in use; weak password; account agreement not accepted, or not the current version; invalid role; stores or region missing, not allowed, or not found for the role; caller not permitted |

###### EditUser

```js
EditUser(UserID : int, Username? : string, Password? : string, Email? : string, Role? : string, Preferences? : Preference[], StoreIDs? : int[], RegionID? : int)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `UserID`; every other parameter is optional, and only the fields that are given are changed <br> `StoreIDs`, `RegionID`: the new role's stores or region. Required when `Role` changes to a role that needs them (see the staff scope table under `UpdateStaffAssignments()`). |
| **Permissions** | The user themselves (all fields except `Role`); an admin for the user's store; a super_admin. An admin who needs a change outside their authority (e.g., on a logistics_manager account) submits an Appeal instead (see `SubmitAppeal()`). |
| **Behavior** | 1. Searches for the user in the User table <br> 2. Updates each field that was given. A new password is re-hashed. A new email is re-encrypted, its `emailHash` is recomputed, and it must be confirmed again. <br> 3. If `Preferences` is given, replaces the user's Preference rows with the new list <br> 4. If `Role` changes, calls `UpdateStaffAssignments()` with the new role's `StoreIDs` and `RegionID`, so the account's scope always matches its role. Changing to `account_user` or `super_admin` removes every StaffAssignment row and clears `regionId`. <br> 5. Writes an AuditLog entry with the before and after values for role changes and changes made by an admin |
| **Returns** | The updated User, or an error |
| **Errors** | User not found; username or email already in use; invalid role; any error from `UpdateStaffAssignments()`; caller not permitted |

###### UpdateStaffAssignments

```js
UpdateStaffAssignments(UserID : int, StoreIDs? : int[], RegionID? : int)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `UserID`: the staff account <br> `StoreIDs`: the complete new list of stores the account covers; replaces the current list <br> `RegionID`: the new region, for a logistics_manager |
| **Permissions** | A super_admin. `EditUser()` also calls it when a role changes. |
| **Behavior** | 1. Searches for the user and checks `StoreIDs` and `RegionID` against the staff scope table for the user's role. Every store must exist and be active, and the region must exist. <br> 2. Inside `transaction.atomic()`, replaces the user's StaffAssignment rows with one for each store in `StoreIDs` (or sets `regionId`), and adds a SyncOutbox row. Like freezing an account, a removed assignment is sent to every node right away instead of waiting for the next sync, so the account loses access at once. <br> 3. Revokes the user's login tokens, since a token carries the store scope it was issued with. The user signs in again to get a token with the new scope. <br> 4. For repair_staff, reassigns their open MaintenanceSchedule visits at stores they no longer cover, using the same rule as the Machine Maintenance Module (the repair staff member for the store with the fewest open visits), and notifies the new assignees <br> 5. Writes an AuditLog entry with the before and after stores or region |
| **Returns** | The user's new stores or region |
| **Errors** | User not found; stores or region missing, not allowed, or not found for the role; store inactive; caller not permitted |

Each role's scope is set as follows. Any other combination is rejected.

| Role | `StoreIDs` | `RegionID` |
| :---- | :---- | :---- |
| `account_user` | None | None |
| `manager` | Exactly one store | None |
| `admin` | Exactly one store | None |
| `repair_staff` | One or more stores | None |
| `logistics_manager` | None | Required |
| `super_admin` | None (covers every store) | None |

###### DeleteUser

```js
DeleteUser(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `UserID`: the id of the user to delete |
| **Permissions** | The user themselves; an admin for the user's store; a super_admin |
| **Behavior** | 1. Searches for the user in the User table <br> 2. Deletes the user's Preference, FavoriteDrink, Rating, and StaffAssignment rows <br> 3. Sets `userId` to null on the user's Orders so store revenue history is kept <br> 4. Deletes the User row <br> 5. Writes an AuditLog entry |
| **Returns** | True if the operation succeeded, or an error |
| **Errors** | User not found; caller not permitted |

###### GetNotifications

```js
GetNotifications(UnreadOnly : bool = false, Types? : string[], StoreID? : int, Before? : datetime, Limit : int = 50)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `UnreadOnly`: only returns notifications that have not been read <br> `Types`: limits the result to these types (e.g., `order update`, `low stock`, `machine warning`) <br> `StoreID`: limits the result to notifications about one store, for staff who cover several stores <br> `Before`: returns notifications sent before this time, for loading older pages <br> `Limit`: the number of notifications to return (default 50, at most 200) |
| **Permissions** | Any logged-in user, for their own notifications only. Every role's dashboard uses this function, so there is no separate version for each dashboard. |
| **Behavior** | 1. Searches the Notification table for rows whose `userId` is the caller, filtered by the parameters given <br> 2. Sorts them newest first <br> 3. Counts the caller's unread notifications, for the badge on the dashboard |
| **Returns** | A list of notifications (id, type, message, storeId, orderId, inventoryId, machineId, qrCodeId, isRead, timestamp) and the total number unread |
| **Errors** | Invalid type; limit out of range; caller not logged in |

###### MarkNotificationRead

```js
MarkNotificationRead(NotificationIDs? : int[], All : bool = false)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `NotificationIDs`: the notifications to mark as read <br> `All`: when true, marks every one of the caller's notifications as read. Either `NotificationIDs` or `All` must be given. |
| **Permissions** | Any logged-in user, for their own notifications only |
| **Behavior** | 1. Searches the Notification table for the given ids (or all of the caller's unread notifications) and checks that each one belongs to the caller. A notification belonging to someone else is treated as not found. <br> 2. Sets `isRead` to true and adds a SyncOutbox row so the change appears at other stores |
| **Returns** | The number of notifications marked as read and the caller's new unread count |
| **Errors** | Neither `NotificationIDs` nor `All` given; notification not found; caller not logged in |

###### SubmitAppeal

```js
SubmitAppeal(RequestedAction : string, Reason : string, TargetUserID? : int)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `RequestedAction`: what the admin wants done: `freeze_account`, `unfreeze_account`, `delete_account`, `change_role`, `edit_account`, or `other` <br> `Reason`: why the action is needed and, for `change_role`, `edit_account`, and `other`, exactly what should change; 10 to 1,000 characters <br> `TargetUserID`: the account the appeal is about; required for every action except `other` |
| **Permissions** | An admin. Admins submit appeals for actions outside their own authority, such as an action on a logistics_manager's account or on an account whose home store is another store (see `EditUser()` and `SetUserFrozen()`). |
| **Behavior** | 1. Takes the admin's store from their StaffAssignment <br> 2. If `TargetUserID` is given, checks that the account is connected to the admin's store: its `homeStoreId` is the store, it is staff assigned to the store, or it is the logistics_manager for the store's region. This keeps admins from filing appeals about accounts they have no reason to deal with. <br> 3. Rejects the appeal if the admin could take the action themselves (e.g., freezing an account whose home store is their own store), and says which function to use instead <br> 4. Checks that the admin has no other `open` appeal for the same action on the same account <br> 5. Inside `transaction.atomic()`, creates the Appeal row with `submittedByUserId`, `storeId`, `targetUserId`, `requestedAction`, `reason`, `status` set to `open`, and `createdAt`, and adds a SyncOutbox row <br> 6. Sends a Notification to every super_admin saying a new appeal is waiting for review |
| **Returns** | The new Appeal (id, storeId, targetUserId, requestedAction, reason, status, createdAt) |
| **Errors** | Invalid action; reason missing, too short, or too long; target account missing (when required) or not found; target account not connected to the admin's store; action is within the admin's own authority; same appeal already open; caller not permitted |

###### GetAppeals

```js
GetAppeals(Statuses? : string[], StoreID? : int, TargetUserID? : int, AppealID? : int)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `Statuses`: limits the result to these statuses; when left out, `open` appeals are returned <br> `StoreID`: limits the result to appeals from one store <br> `TargetUserID`: limits the result to appeals about one account <br> `AppealID`: returns only this appeal |
| **Permissions** | A super_admin, for every appeal; an admin, for the appeals they submitted |
| **Behavior** | 1. Searches the Appeal table, filtered by the parameters given. For an admin, only appeals with `submittedByUserId` set to the caller are searched. <br> 2. Loads each appeal's store, the submitting admin, the target account, and the reviewing super_admin <br> 3. Sorts open appeals oldest first, so the appeals waiting longest are seen first. Resolved appeals are sorted newest first. |
| **Returns** | A list of appeals (id, store id and name, submitting admin's id and username, target account's id, username, role, and isFrozen, requestedAction, reason, status, reviewedByUserId, reviewNotes, createdAt, resolvedAt). The target's email and other personal data are not returned; a super_admin uses `RequestUserInfo()` if they need it. |
| **Errors** | Store, user, or appeal not found; invalid status; caller not permitted |

###### ReviewAppeal

```js
ReviewAppeal(AppealID : int, Approve : bool, ReviewNotes : string)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `AppealID`: the appeal being reviewed <br> `Approve`: true to approve the appeal, false to deny it <br> `ReviewNotes`: the super_admin's response to the admin, 1 to 1,000 characters |
| **Permissions** | A super_admin. A super_admin cannot review an appeal about their own account. |
| **Behavior** | 1. Searches for the appeal. It must be `open`. <br> 2. **Approve:** <br> &nbsp;&nbsp;• `freeze_account` and `unfreeze_account` are carried out by calling `SetUserFrozen(TargetUserID, Frozen)` as the super_admin <br> &nbsp;&nbsp;• `delete_account` is carried out by calling `DeleteUser(TargetUserID)` as the super_admin <br> &nbsp;&nbsp;• `change_role`, `edit_account`, and `other` need details that only the reason describes, so the super_admin makes the change themselves (e.g., with `EditUser()`) before approving. `ReviewNotes` should say what was changed. <br> If the action fails (e.g., the account no longer exists), the appeal stays `open` and the error is returned. <br> 3. **Deny:** nothing is changed on the target account <br> 4. Inside `transaction.atomic()`, sets the appeal's `status` to `approved` or `denied`, `reviewedByUserId` to the caller, `reviewNotes`, and `resolvedAt`, and adds a SyncOutbox row <br> 5. Writes an AuditLog entry (`appeal approved` or `appeal denied`, entity type Appeal) that also names the action taken. The action's own function writes its own AuditLog entry as well. <br> 6. Sends the submitting admin a Notification with the decision and `ReviewNotes` |
| **Returns** | The updated Appeal (same format as `GetAppeals()`) |
| **Errors** | Appeal not found; appeal already resolved; review notes missing or too long; appeal is about the caller's own account; any error from the action's function (e.g., user not found); caller not permitted |

###### RegisterStore

```js
RegisterStore(Name : string, RegionID : int, Address : string, Latitude : float, Longitude : float, TimeZone : string, OpeningHours : object, PublicKey : string)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `Name`: the store's display name <br> `RegionID`: the region the store belongs to <br> `Address`: the store's physical address <br> `Latitude`, `Longitude`: the store's coordinates <br> `TimeZone`: the store's IANA time zone name (e.g., `America/Denver`). Opening hours are in this time zone, and revenue is counted by the store's local date in it. <br> `OpeningHours`: a list of (dayOfWeek, openTime, closeTime), at most one for each day. `dayOfWeek` runs from 0 (Monday) to 6 (Sunday), and the times are in the store's local time. A day that is not listed is a day the store is closed. A `closeTime` earlier than `openTime` means the store closes after midnight. <br> `PublicKey`: the store node's public signing key. The node creates its own key pair during setup, and its private key never leaves the node. |
| **Permissions** | A super_admin |
| **Behavior** | 1. Checks that the region exists, the address is not already used by another store, the coordinates are in range, `TimeZone` is a valid IANA time zone name (one of Python's `zoneinfo.available_timezones()`), and each day's hours are valid (no day listed twice, and `openTime` is not the same as `closeTime`) <br> 2. Checks that `PublicKey` is a valid public key and is not used by any other store <br> 3. Finds the nearest supply hub. If no hub is within 1,000 miles, the store is still registered, and the result includes a warning, since nothing could supply it. <br> 4. Inside `transaction.atomic()`, creates the Store row with `isActive` set to false and a StoreHours row for each day in `OpeningHours`, and adds a SyncOutbox row for the Store and its StoreHours. The store is turned on with `UpdateStore()` once its node has received the global data and is ready to take orders. <br> 5. Writes an AuditLog entry |
| **Returns** | The new Store (id, name, regionId, address, latitude, longitude, timeZone, isActive) with its StoreHours (dayOfWeek, openTime, closeTime), the nearest hub and its distance, and a warning if no hub is within 1,000 miles |
| **Errors** | Region not found; address already in use; coordinates out of range; time zone invalid; opening hours invalid; public key invalid or already in use; caller not permitted |

###### UpdateStore

```js
UpdateStore(StoreID : int, Name? : string, Address? : string, Latitude? : float, Longitude? : float, TimeZone? : string, OpeningHours? : object, IsActive? : bool)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `StoreID`; every other parameter is optional, and only the fields that are given are changed <br> `IsActive`: turns the store on or off. A store's region cannot be changed, since its staff and supply scopes depend on it. |
| **Permissions** | An admin for the store, for `OpeningHours` only; a super_admin, for every field. Admins cannot change the store list, so only a super_admin can change the other fields. |
| **Behavior** | 1. Searches for the store and checks each field given, as in `RegisterStore()` <br> 2. Inside `transaction.atomic()`, updates the Store row. When `OpeningHours` is given, it replaces the whole week: each listed day's StoreHours row is created or has its `openTime` and `closeTime` updated, and the rows for days that are not listed are deleted. Adds a SyncOutbox row for the Store and for any StoreHours rows that were created, updated, or deleted. <br> 3. **Opening hours:** orders already scheduled outside the new hours are kept, and their users are sent a Notification so they can change or cancel them <br> 4. **Turning off:** the store stops taking new orders, and orders already placed are still finished. Turning a store on is only allowed while it has a public key (see `RevokeStoreKey()`). <br> 5. **New location:** lists any SupplySchedules whose hub is now more than 1,000 miles away, so a logistics_manager can move them <br> 6. **New time zone:** opening hours keep the same local times in the new time zone. Revenue already calculated for past days is not recalculated; later days use the new time zone. <br> 7. Writes an AuditLog entry with the before and after values |
| **Returns** | The updated Store, and any warnings from steps 3 and 5 |
| **Errors** | Store not found; any check from `RegisterStore()`; store has no public key (when turning on); caller not permitted |

###### RegisterSupplyHub

```js
RegisterSupplyHub(Name : string, RegionID : int, Address : string, Latitude : float, Longitude : float, TimeZone : string)
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `Name`: the hub's display name <br> `RegionID`: the region the hub belongs to <br> `Address`: the hub's physical address <br> `Latitude`, `Longitude`: the hub's coordinates, used for the 1,000-mile delivery limit <br> `TimeZone`: the hub's IANA time zone name (e.g., `America/Denver`), used for the hub's local dates |
| **Permissions** | A super_admin |
| **Behavior** | 1. Checks that the region exists, the address is not already used by another hub, the coordinates are in range, and `TimeZone` is a valid IANA time zone name, as in `RegisterStore()` <br> 2. Inside `transaction.atomic()`, creates the SupplyHub row and adds a SyncOutbox row <br> 3. Lists the stores in the region that are more than 1,000 miles from the hub, since this hub cannot supply them <br> 4. Writes an AuditLog entry |
| **Returns** | The new SupplyHub (id, name, regionId, address, latitude, longitude, timeZone) and the stores in the region it cannot reach |
| **Errors** | Region not found; address already in use; coordinates out of range; time zone invalid; caller not permitted |

##### Authentication service

###### AuthenticateUser

```js
AuthenticateUser(UsernameOrEmail : string, Password : string)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `UsernameOrEmail`: the username or the email address; `Password` |
| **Permissions** | Anyone |
| **Behavior** | 1. Looks up the user by username, or by `emailHash` if an email was given <br> 2. Verifies the password against the stored hash <br> 3. Rejects frozen accounts and accounts whose email is not confirmed <br> 4. Updates `lastLogin` <br> 5. Issues a signed login token (JWT) that every store node accepts, so the user stays signed in when they reopen the app <br> 6. Compares the user's `agreementVersion` with the current version of the account agreement, which is kept in the server's configuration. If it is null or older, the sign-in still succeeds, but `agreementRequired` is true. Until the user calls `AcceptAgreement()`, every request with their token is rejected with "agreement required", except `AcceptAgreement()` and `EndSession()`. |
| **Returns** | The login token, the user's id, their role, and `agreementRequired` (true when the app must show the current agreement and call `AcceptAgreement()` before anything else) |
| **Errors** | Invalid username/email or password (one message for both); account frozen; email not confirmed |

###### SendConfirmationEmail

```js
SendConfirmationEmail(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `UserID`: the user who needs to confirm their email |
| **Permissions** | Called by `CreateUserAccount()` and `EditUser()`; the user themselves can ask for it to be sent again |
| **Behavior** | 1. Creates a single-use confirmation token that expires <br> 2. Emails the user a link containing the token |
| **Returns** | True if the email was sent, or an error |
| **Errors** | User not found; email already confirmed; email could not be sent |

###### ConfirmEmail

```js
ConfirmEmail(Token : string)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `Token`: the token from the confirmation link |
| **Permissions** | Anyone holding a valid token |
| **Behavior** | 1. Checks that the token is valid, unused, and not expired <br> 2. Marks the user's email as confirmed and marks the token as used |
| **Returns** | True if the email was confirmed, or an error |
| **Errors** | Token invalid, used, or expired |

###### AcceptAgreement

```js
AcceptAgreement(AgreementVersion : string)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `AgreementVersion`: the version of the account agreement the app showed the user |
| **Permissions** | Any signed-in user, for their own account only |
| **Behavior** | 1. Checks that `AgreementVersion` is the current version of the account agreement. An older version is rejected, so the user always accepts the terms that are in effect. <br> 2. Inside `transaction.atomic()`, sets the caller's `agreementVersion` to `AgreementVersion` and `agreementAcceptedAt` to the current time, and adds a SyncOutbox row <br> 3. Writes an AuditLog entry (`agreement accepted`, entity type User) with the version. The User row only keeps the latest acceptance, so the audit log is the record of every version the user has accepted. |
| **Returns** | The accepted `agreementVersion` and `agreementAcceptedAt` |
| **Errors** | Agreement version is not the current version; not signed in |

`CreateUserAccount()` records the agreement for users who sign up themselves. `AcceptAgreement()` covers everyone else: staff whose accounts were created for them, and any user signing in after a new version of the agreement is published (see `AuthenticateUser()`).

###### EndSession

```js
EndSession(Token : string)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `Token`: the caller's login token |
| **Permissions** | The token's owner |
| **Behavior** | 1. Revokes the login token so it can no longer be used <br> 2. The app deletes its stored copy of the token |
| **Returns** | True if the user was signed out |
| **Errors** | Token invalid |

###### GetAccessibleInterfaces

```js
GetAccessibleInterfaces(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `UserID`: the signed-in user |
| **Permissions** | The user themselves |
| **Behavior** | 1. Reads the user's role <br> 2. Maps the role to the interfaces it may open, using the table below. Every account can also use the customer app to order. <br> 3. Adds the stores or region each dashboard is limited to, from StaffAssignment or `regionId`. A staff account with no stores or region assigned still gets its dashboard, which shows that none are assigned yet. |
| **Returns** | A list of interfaces and the stores or region each one covers |
| **Errors** | User not found |

This function only tells the app which screens to show. Every function still checks the caller's role and scope on the server.

| Role | Interface | Covers |
| :---- | :---- | :---- |
| `account_user` | Customer app only | Their own account |
| `manager` | Manager dashboard | Their store |
| `admin` | Admin dashboard | Their store |
| `repair_staff` | Repair schedule dashboard | Their assigned stores |
| `logistics_manager` | Supply dashboard | Their region |
| `super_admin` | Super admin dashboard (opens the admin dashboard for any store), plus the repair schedule and supply dashboards | Every store and region |

###### SetUserFrozen

```js
SetUserFrozen(UserID : int, Frozen : bool)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `UserID`: the account to freeze or unfreeze; `Frozen`: true to freeze, false to unfreeze |
| **Permissions** | An admin for the user's store; a super_admin. Any other admin request goes through an Appeal (see `SubmitAppeal()`). |
| **Behavior** | 1. Sets `isFrozen` on the user <br> 2. When freezing, revokes the user's login tokens so they are signed out <br> 3. Writes an AuditLog entry |
| **Returns** | True if the operation succeeded, or an error |
| **Errors** | User not found; caller not permitted |

###### RevokeStoreKey

```js
RevokeStoreKey(StoreID : int, Reason : string, NewPublicKey? : string)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `StoreID`: the store whose key is revoked <br> `Reason`: why the key is being revoked (e.g., the store node was hacked), 10 to 1,000 characters <br> `NewPublicKey`: the store's new public key, once its node has been rebuilt and has created a new key pair. When left out, the store is left with no key until this function is called again with one. |
| **Permissions** | A super_admin |
| **Behavior** | 1. Searches for the store. `NewPublicKey`, if given, must be a valid public key that is not the old key and is not used by any other store. <br> 2. Inside `transaction.atomic()`, replaces the store's `publicKey` with `NewPublicKey`, or clears it. A store with no key is turned off (`isActive` set to false). Adds a SyncOutbox row. <br> 3. Sends the change to every node right away instead of waiting for the next sync. From then on, every node rejects changes signed with the old key, since they no longer match the store's `publicKey`, including changes that arrive late. <br> 4. Once the store has a new key, any of its changes that other nodes had not yet accepted are signed again with the new key and sent again from its SyncOutbox, so no real changes are lost <br> 5. Writes an AuditLog entry (`store key revoked`) with the reason, and sends a Notification to the other super_admins and to the store's managers and admins |
| **Returns** | The store (id, name, isActive) and whether it now has a key |
| **Errors** | Store not found; reason missing, too short, or too long; new key invalid, the same as the old key, or used by another store; caller not permitted |

##### Recommendation service

###### GetOrderHistory

```js
GetOrderHistory(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | Recommendation service |
| **Parameters** | `UserID`: the user whose orders are returned |
| **Permissions** | The user themselves; an admin for the user's store; a super_admin |
| **Behavior** | 1. Searches the Order table for orders with this `userId`, newest first, including their drinks |
| **Returns** | A list of Orders, or an error |
| **Errors** | User not found; caller not permitted |

###### AddFavoriteDrink / RemoveFavoriteDrink

```js
AddFavoriteDrink(UserID : int, DrinkID : int)
RemoveFavoriteDrink(UserID : int, DrinkID : int)
```

| | |
| :---- | :---- |
| **Service** | Recommendation service |
| **Parameters** | `UserID`; `DrinkID`: the drink to favorite or unfavorite |
| **Permissions** | The user themselves |
| **Behavior** | Add: creates a FavoriteDrink row. Adding a favorite that already exists does nothing. <br> Remove: deletes the FavoriteDrink row if it exists. |
| **Returns** | True if the operation succeeded, or an error |
| **Errors** | User or drink not found; caller not permitted |

###### GetFavoriteDrinks

```js
GetFavoriteDrinks(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | Recommendation service |
| **Parameters** | `UserID`: the user whose favorites are returned |
| **Permissions** | The user themselves |
| **Behavior** | Searches the FavoriteDrink table for this user and loads each drink |
| **Returns** | A list of Drinks |
| **Errors** | User not found; caller not permitted |

###### RateDrink

```js
RateDrink(UserID : int, DrinkID : int, OrderID : int, Rating : int, Comment? : string)
```

| | |
| :---- | :---- |
| **Service** | Recommendation service |
| **Parameters** | `UserID`; `DrinkID`; `OrderID`: the order the drink came from; `Rating`: 0 to 5 stars; `Comment`: an optional review |
| **Permissions** | The user themselves |
| **Behavior** | 1. Checks that the order belongs to the user and contains the drink <br> 2. Creates a Rating row, or updates the user's existing rating for this drink, since a user can rate each drink at most once <br> 3. If the rating is 2 stars or lower, opens a SupportTicket with `type` set to `complaint`, `status` set to `open`, and `userId`, `storeId`, `orderId`, and `ratingId` set from the user, the order, and the Rating. `Comment` (if given) is added to the ticket as a ChatMessage from the user. If this rating already has a ticket, it is used instead of opening another one, since each rating has at most one ticket: <br> &nbsp;&nbsp;• if the ticket is not resolved, the new comment is added to it <br> &nbsp;&nbsp;• if the ticket is resolved, it is reopened: `status` is set to `open`, `resolvedAt` and `resolvedByUserId` are cleared, `storeId` and `orderId` are set from the new order, and the new comment is added to it <br> 4. When a ticket is opened or reopened, sends a Notification (with `storeId` and `orderId`) to each manager for the order's store, so the complaint appears in `GetSupportTickets()` |
| **Returns** | The saved Rating, and the ticket id if a ticket was opened, reopened, or updated; or an error |
| **Errors** | Order does not belong to the user or does not contain the drink; rating out of range |

#### Order Management Module



The Order Management Module is split into the three services described in the High-Level Design: the Order service, the Payment service, and the Order completion service. As in the User Management Module, the caller's identity, role, and store scope come from their login token, not from values the app sends. Orders are store-local data. Each order is written only by the store node that owns it, and every write also adds a SyncOutbox row in the same transaction. Staff can only see orders for the stores in their scope (`Order.objects.for_user()`).

An order moves through the following statuses. No other transitions are allowed.

![Order Management Module](misc/BackendUML/OrderManagementModule.png)

| From | To | Triggered by |
| :---- | :---- | :---- |
| (new) | `scheduled` | `CreateOrder()` with `StartMethod = scheduled_time` |
| (new) | `waiting_to_start` | `CreateOrder()` with `StartMethod = start_button` or `geolocation` |
| `scheduled` | `waiting_to_start` | Order completion service, when the scheduled time is close |
| `waiting_to_start` | `in_progress` | The user presses start, the user comes within 500 yards of the store (geolocation), or the scheduled time arrives. Only allowed once the order is paid in full (see the Payment service) and while no refund is waiting for review. |
| `in_progress` | `ready` | The store system, after the order is placed in a pickup cooler |
| `ready` | `picked_up` | The store system, when the pickup code is entered at the cooler |
| `ready` | `thrown_out` | The store system, when the order has waited in the cooler too long |
| `scheduled`, `waiting_to_start` | `canceled` | The user or store staff. Not allowed once `startedAt` is set. |

##### Order service

###### CreateOrder

```js
CreateOrder(UserID? : int, StoreID : int, Items : OrderItem[], StartMethod : string, ScheduledReadyTime? : datetime, StripeID? : string, OriginalOrderID? : int)
```

| | |
| :---- | :---- |
| **Service** | Order service |
| **Parameters** | `UserID`: the user placing the order; left out for general users ordering without an account <br> `StoreID`: the store that will make the order <br> `Items`: a list of (drinkId, quantity) pairs; must contain at least one item <br> `StartMethod`: `start_button`, `scheduled_time`, or `geolocation` <br> `ScheduledReadyTime`: when the user wants the order ready; required when `StartMethod` is `scheduled_time` <br> `StripeID`: the Stripe PaymentIntent id from checkout, if the order has been paid for <br> `OriginalOrderID`: the order being remade, for free remakes only |
| **Permissions** | Anyone can create an order for themselves. If `UserID` is given, it must match the caller's login token. Only the AI Chatbot Module's Remake service and staff for the original order's store can set `OriginalOrderID`. |
| **Behavior** | 1. Checks that the store exists, is active, and (for `start_button`) is open now. A `ScheduledReadyTime` must be in the future and at a time the store is open. A store is **open** at a given time when that time, converted to the store's `timeZone`, falls between `openTime` and `closeTime` of that day's StoreHours row, or of the previous day's row when that row closes after midnight. A day with no row is closed. <br> 2. Checks that every drink exists, is active, and that the store has stock of each drink's ingredients. Stock is not reduced yet; it is reduced when the order moves to `in_progress`. <br> 3. Inside `transaction.atomic()`, creates the Order row with `storeId`, `userId`, `startMethod`, `scheduledReadyTime`, and `createdAt`. The status is `scheduled` for `scheduled_time` and `waiting_to_start` otherwise. <br> 4. Creates an OrderItem row for each item, copying the drink's current `basePrice` into `unitPrice` <br> 5. Calculates `totalPrice` from the OrderItems on the server. Prices sent by the app are ignored. A remake order has a `totalPrice` of 0. <br> 6. Generates a unique `pickupCode` and the order's QRCode row <br> 7. Adds a SyncOutbox row for the Order and its OrderItems <br> 8. If `StripeID` is given, passes it to the Payment service, which verifies the PaymentIntent with Stripe and creates the Payment row <br> 9. Sends the user an order update Notification |
| **Returns** | The new Order (see `GetOrderInfo()`), or an error |
| **Errors** | No items given; drink not found or inactive; ingredient out of stock; store not found, inactive, or closed; scheduled time invalid; payment could not be verified; caller not permitted |

###### GetOrderInfo

```js
GetOrderInfo(OrderID : int, PickupCode? : string)
```

| | |
| :---- | :---- |
| **Service** | Order service |
| **Parameters** | `OrderID`: the order to look up <br> `PickupCode`: required for general users, who have no login token to prove the order is theirs |
| **Permissions** | The user who placed the order; a general user who gives the order's `PickupCode`; a manager or admin for the order's store; a super_admin |
| **Behavior** | 1. Searches for the order in the caller's scoped Order table. If the order belongs to another store, the request is sent to that store's node, or to a peer holding its backup copy if that node is offline. <br> 2. Loads the order's OrderItems and each item's Drink with its DrinkIngredients <br> 3. Loads the order's Payments and any Refunds |
| **Returns** | The Order (id, userId, storeId, status, startMethod, scheduledReadyTime, totalPrice, originalOrderId, createdAt, startedAt, readyAt, pickedUpAt), its items (drink details, quantity, unitPrice), and a payment summary (amount, paymentMethod, paymentStatus, refunded amount). `pickupCode`, the QR code, and `coolerId` are only returned to the user who placed the order and to staff for the order's store. Card details are never returned. |
| **Errors** | Order not found; pickup code incorrect; caller not permitted. An order outside the caller's scope returns "not found" so callers cannot tell which order IDs exist. |

###### UpdateOrder

```js
UpdateOrder(OrderID : int, Status? : string, AddItems? : OrderItem[], RemoveItems? : int[], StartMethod? : string, ScheduledReadyTime? : datetime, CoolerID? : int)
```

| | |
| :---- | :---- |
| **Service** | Order service |
| **Parameters** | `OrderID`; every other parameter is optional, and only the fields that are given are changed <br> `Status`: the new status (see the status table above) <br> `AddItems`: a list of (drinkId, quantity) pairs to add <br> `RemoveItems`: a list of drink ids to remove <br> `StartMethod`, `ScheduledReadyTime`: change how or when the order starts <br> `CoolerID`: the pickup cooler the order was placed in; required when `Status` is `ready` |
| **Permissions** | The user who placed the order may change items, `StartMethod`, and `ScheduledReadyTime`, start the order (`in_progress` with `start_button`), and cancel it. The store system and staff for the order's store may make any allowed status change and set `CoolerID`. A super_admin may cancel any order. |
| **Behavior** | 1. Searches for the order in the caller's scoped Order table <br> 2. Rejects changes to items, `StartMethod`, and `ScheduledReadyTime` once `startedAt` is set. Items also cannot change once a payment has succeeded; the user cancels and orders again instead. <br> 3. Adds or removes OrderItem rows and recalculates `totalPrice`. The order must still have at least one item afterward. <br> 4. If `Status` is given, checks that the change is allowed by the status table, then: <br> &nbsp;&nbsp;• `in_progress`: checks that the order is paid in full (see the Payment service; free remakes always are) and that the order has no Refund waiting for review (see `RequestRefund()`), sets `startedAt`, and adds InventoryUsage rows (reason `order`) for each ingredient used <br> &nbsp;&nbsp;• `ready`: sets `readyAt` and `coolerId`, marks the PickupCooler as in use, and sends the user a pickup Notification with the QR code <br> &nbsp;&nbsp;• `picked_up` / `thrown_out`: sets `pickedUpAt` (for `picked_up`) and frees the PickupCooler <br> &nbsp;&nbsp;• `canceled`: calls `RefundPayment()` for every successful payment, so the order is refunded automatically. If the order already has Refund rows that are `requested` or `approved` (see `RequestRefund()` and `ReviewRefund()`), the Payment service completes those rows instead of creating new ones, so a payment is never refunded twice. Inventory is not touched because the drinks were never made. <br> 5. Adds a SyncOutbox row for the change, inside the same transaction as steps 3 and 4 <br> 6. Sends the user an order update Notification for any status change, and writes an AuditLog entry when staff cancel an order |
| **Returns** | The updated Order (see `GetOrderInfo()`), or an error |
| **Errors** | Order not found; status change not allowed; order already started; order already paid (for item changes); order not paid in full (for `in_progress`); refund waiting for review (for `in_progress`); order would have no items; drink not found or inactive; cooler not found or in use; caller not permitted |

###### GetStoreOrders

```js
GetStoreOrders(StoreID : int, Statuses? : string[], StartDate? : date, EndDate? : date, Before? : datetime, Limit : int = 50)
```

| | |
| :---- | :---- |
| **Service** | Order service |
| **Parameters** | `StoreID`: the store whose orders are listed <br> `Statuses`: limits the result to these statuses; when left out, only active orders are returned (`scheduled`, `waiting_to_start`, `in_progress`, `ready`) <br> `StartDate`, `EndDate`: limits the result to orders created in this range, for order history <br> `Before`: returns orders created before this time, for loading older pages <br> `Limit`: the number of orders to return (default 50, at most 200) |
| **Permissions** | A manager or admin for the store; a super_admin; the store system |
| **Behavior** | 1. Searches the caller's scoped Order table for the store, filtered by the parameters given <br> 2. Loads each order's OrderItems and payment summary <br> 3. Sorts active orders by when they need to be ready (`scheduledReadyTime`, or `createdAt` if there is none), so the queue shows the most urgent order first. Order history is sorted newest first. <br> 4. Marks orders that are on hold for a refund request (see `RequestRefund()`) |
| **Returns** | A list of orders (id, status, startMethod, scheduledReadyTime, totalPrice, originalOrderId, coolerId, createdAt, startedAt, readyAt, pickedUpAt, `isOnHold`), each with its items (drink name, quantity) and payment status. The user's username is included for account users; emails are never returned. `pickupCode` and the QR code are left out of the list and are only returned by `GetOrderInfo()`. |
| **Errors** | Store not found; invalid status; invalid date range; limit out of range; caller not permitted |

##### Payment service

Card payments go through Stripe. CodePop stores only Stripe's PaymentIntent id (`processorPaymentId`) and the payment's status, never card details. The amount of every payment is set on the server from the order's `totalPrice`, never from a value the app sends.

An order is **paid in full** when its successful payments, minus their completed refunds, add up to at least its `totalPrice`. Free remakes (`totalPrice` of 0) are always paid in full. `UpdateOrder()` only lets an order move to `in_progress` once it is paid in full.

###### StartCardPayment

```js
StartCardPayment(OrderID : int, Amount? : float, PickupCode? : string)
```

| | |
| :---- | :---- |
| **Service** | Payment service |
| **Parameters** | `OrderID`: the order being paid for <br> `Amount`: the amount to pay now, for splitting a bill; defaults to everything still owed <br> `PickupCode`: required for general users, and for anyone paying part of an order they did not place |
| **Permissions** | The user who placed the order; anyone who gives the order's `PickupCode`, so a bill can be split |
| **Behavior** | 1. Searches for the order and checks that it has not started (`startedAt` is null) and is not canceled <br> 2. Works out what is still owed: `totalPrice` minus successful and pending payments. `Amount` must be at least $0.50 (Stripe's minimum) and no more than what is owed. <br> 3. Creates a Stripe PaymentIntent for `Amount`, with the order and store ids in its metadata and an idempotency key, so a retried request does not charge twice <br> 4. Inside `transaction.atomic()`, creates a Payment row with `paymentMethod` card, `paymentStatus` pending, `processorPaymentId`, `amount`, and `userId` (the caller, or null for a general user), and adds a SyncOutbox row <br> 5. If the store's node cannot reach Stripe, the Payment row is saved as `queued` instead, and the user is told the payment will be finished when the store is back online (see `ProcessQueuedPayments()`) |
| **Returns** | The Payment (id, amount, paymentStatus), the PaymentIntent's client secret for the app's Stripe checkout (not returned for a queued payment), and the amount still owed |
| **Errors** | Order not found; pickup code incorrect; order already started or canceled; nothing owed; amount below $0.50 or more than is owed; caller not permitted |

###### ConfirmCardPayment

```js
ConfirmCardPayment(ProcessorPaymentID : string)
```

| | |
| :---- | :---- |
| **Service** | Payment service |
| **Parameters** | `ProcessorPaymentID`: the Stripe PaymentIntent id |
| **Permissions** | Stripe's webhook (the request's Stripe signature is checked); the app, after checkout; `CreateOrder()`, when it is given a `StripeID` |
| **Behavior** | 1. Searches for the Payment with this `processorPaymentId`. If it is already `successful` or `failed`, returns it unchanged, so the webhook and the app can both call this safely. <br> 2. Retrieves the PaymentIntent from Stripe. The status the caller sends is never trusted. <br> 3. Checks that the PaymentIntent's amount, currency, and order id match the Payment. A mismatch marks the Payment `failed` and writes an AuditLog entry. <br> 4. Inside `transaction.atomic()`, sets `paymentStatus` to `successful` (Stripe status `succeeded`) or `failed` (`canceled` or `requires_payment_method`) and sets `createdAt`. A payment that is still `processing` stays `pending`. Adds a SyncOutbox row. <br> 5. If the order was canceled before the payment succeeded, calls `RefundPayment()` straight away <br> 6. Sends the user an order update Notification saying the payment was received, or that it failed and they should try again |
| **Returns** | The Payment (id, amount, paymentStatus, createdAt) and whether the order is now paid in full |
| **Errors** | Payment not found; amount or order does not match; Stripe could not be reached (the Payment stays pending and `ProcessQueuedPayments()` checks it again later); webhook signature invalid |

###### PayWithPoints

```js
PayWithPoints(OrderID : int, Points : int)
```

| | |
| :---- | :---- |
| **Service** | Payment service |
| **Parameters** | `OrderID`: the order being paid for <br> `Points`: the number of loyalty points to spend |
| **Permissions** | The account user who placed the order. Loyalty points are marked *(C)* in the High-Level Design, so this function can wait until loyalty is built. |
| **Behavior** | 1. Searches for the order and checks that it has not started and is not canceled <br> 2. Converts `Points` to a dollar amount using the point value in the loyalty configuration. The amount must be no more than what is still owed. <br> 3. Sends the spend to the user's home store (`homeStoreId`), which checks the user's balance (the sum of their PointsTransactions) and adds a PointsTransaction of type `spent`. Only the home store approves spends, so the same points cannot be spent at two stores. If the home store is offline, points cannot be spent right now and the user is told to pay by card. <br> 4. Inside `transaction.atomic()`, creates a Payment row with `paymentMethod` loyalty points, `paymentStatus` successful, `amount`, and no `processorPaymentId`, and adds a SyncOutbox row |
| **Returns** | The Payment (id, amount, paymentStatus), the points spent, the user's new balance, and the amount still owed |
| **Errors** | Order not found; order already started or canceled; not enough points; amount more than is owed; home store offline; caller not permitted |

###### RefundPayment

```js
RefundPayment(PaymentID : int, RefundID? : int)
```

| | |
| :---- | :---- |
| **Service** | Payment service |
| **Parameters** | `PaymentID`: the payment to refund <br> `RefundID`: an existing `requested` or `approved` Refund for this payment to complete; when left out, a new Refund is created for everything not yet refunded |
| **Permissions** | Called only by other functions: `UpdateOrder()` when an order is canceled, `ReviewRefund()`, `ConfirmCardPayment()`, and `ProcessQueuedPayments()`. Not exposed to the app. |
| **Behavior** | 1. Searches for the payment. It must be `successful`, and the order must not have started. <br> 2. Uses the given Refund, or creates one with status `approved` for the payment's amount minus anything already refunded <br> 3. **Card:** creates a Stripe Refund for the Refund's amount, using the Refund's id as the idempotency key so a retry can never refund twice. When Stripe confirms it, sets the Refund to `completed`. If Stripe fails, the Refund stays `approved` and `ProcessQueuedPayments()` retries it. <br> 4. **Loyalty points:** sends the refund to the user's home store, which adds a PointsTransaction of type `refunded`, and sets the Refund to `completed` <br> 5. Adds a SyncOutbox row. If the payment was made before today, `CalculateDailyRevenue()` is run again for that day. <br> 6. Sends the user an order update Notification with the amount refunded |
| **Returns** | The Refund (id, paymentId, amount, status) |
| **Errors** | Payment or refund not found; payment not successful; refund does not belong to the payment; nothing left to refund; order already started. A Stripe failure is not returned as an error; the Refund stays `approved` and is retried. |

###### ProcessQueuedPayments

```js
ProcessQueuedPayments()
```

| | |
| :---- | :---- |
| **Service** | Payment service |
| **Parameters** | None |
| **Permissions** | Run by each store node every 5 minutes, and as soon as the node reconnects after being offline. Not exposed to the app. |
| **Behavior** | 1. For each `queued` Payment: creates its Stripe PaymentIntent as in `StartCardPayment()`, sets it to `pending`, and sends the user a Notification asking them to finish paying in the app <br> 2. For each `pending` Payment more than 10 minutes old: calls `ConfirmCardPayment()`, in case the Stripe webhook was missed <br> 3. For each `approved` Refund: calls `RefundPayment()` again, waiting longer between each try. If a refund has kept failing for 24 hours, notifies the store's managers and writes an AuditLog entry so someone can handle it by hand. |
| **Returns** | The number of payments started, payments confirmed, and refunds completed, and the refunds still failing |
| **Errors** | None. Each payment or refund that fails is left to be tried again on the next run. |

Revenue is calculated on each store's node from that store's own Payments, Refunds, and StoreExpenses. Dates are the store's local date. Reports that cover several stores (e.g., a super_admin's nationwide revenue) are sent to each store's node and the results are combined, as described under Cross-Store Reporting in the High-Level Design.

###### CalculateDailyRevenue

```js
CalculateDailyRevenue(StoreID : int, Date : date)
```

| | |
| :---- | :---- |
| **Service** | Payment service |
| **Parameters** | `StoreID`: the store to calculate revenue for <br> `Date`: the day to calculate |
| **Permissions** | Run only by the store node. Not exposed to the app. |
| **Behavior** | 1. Runs every night shortly after the store closes, for that day. It also runs again for a past day whenever something changes that day's totals: a Refund on a payment from that day is completed, a StoreExpense for that day is added, or a payment from that day arrives late through sync. <br> 2. Adds up `grossAmount` from the Payments with `paymentStatus` successful whose `createdAt` is on `Date`. Only card payments are counted; loyalty point payments are not money received. <br> 3. Adds up `refundAmount` from the Refunds with status `completed` whose `createdAt` is on `Date` <br> 4. Adds up `expenseAmount` from the StoreExpenses whose `date` is `Date` <br> 5. Sets `netAmount` to `grossAmount − refundAmount − expenseAmount` <br> 6. Inside `transaction.atomic()`, creates the Revenue row for (`StoreID`, `Date`) or replaces the existing one, since there is exactly one row per store per day, and sets `createdAt` |
| **Returns** | The Revenue row (storeId, date, grossAmount, refundAmount, expenseAmount, netAmount, createdAt) |
| **Errors** | Store not found; date in the future |

###### GetRevenueReport

```js
GetRevenueReport(StoreID? : int, StartDate : date, EndDate : date, GroupBy : string = "day")
```

| | |
| :---- | :---- |
| **Service** | Payment service |
| **Parameters** | `StoreID`: the store to report on; when left out, every store the caller can see is included <br> `StartDate`, `EndDate`: the dates to report on, at most two years apart <br> `GroupBy`: `day` (default), `week`, or `month` |
| **Permissions** | A manager or admin for the store; a super_admin. Leaving out `StoreID` covers the caller's store, or every store (super_admin). logistics_manager and repair_staff cannot see revenue. |
| **Behavior** | 1. Loads the Revenue rows in the date range. Today has no row yet, so if the range includes today, today's totals are calculated the same way as `CalculateDailyRevenue()` without being saved. <br> 2. Adds the rows up by `GroupBy` <br> 3. Calculates the same totals for the same number of days just before `StartDate`, so the dashboard can show the change from the previous period <br> 4. When several stores are included, also returns each store's totals so a super_admin can compare stores |
| **Returns** | A list of periods (start date, grossAmount, refundAmount, expenseAmount, netAmount), the totals for the whole range, the change from the previous period, and, for several stores, each store's totals |
| **Errors** | Store not found; invalid date range; invalid grouping; caller not permitted |

###### AddStoreExpense

```js
AddStoreExpense(StoreID : int, Category : string, Amount : float, Description : string, Date : date)
```

| | |
| :---- | :---- |
| **Service** | Payment service |
| **Parameters** | `StoreID`: the store that spent the money <br> `Category`: `supplies`, `repair`, or `other` <br> `Amount`: the amount spent. Negative only when correcting an earlier expense. <br> `Description`: what the money was spent on, 1 to 200 characters. A correction must say which expense it corrects. <br> `Date`: the day of the expense |
| **Permissions** | A manager or admin for the store; a super_admin. Other modules may also call this when they record spending for a store. |
| **Behavior** | 1. Checks that `Date` is not in the future and that the amount is not 0 <br> 2. Inside `transaction.atomic()`, creates the StoreExpense row and adds a SyncOutbox row. Expenses are never edited or deleted. A mistake is fixed by adding a correcting expense with a negative amount, so the history behind past revenue reports is kept. <br> 3. Writes an AuditLog entry with the amount and the caller <br> 4. If `Date` is before today, calls `CalculateDailyRevenue(StoreID, Date)` |
| **Returns** | The new StoreExpense (id, storeId, category, amount, description, date) |
| **Errors** | Store not found; invalid category; amount is 0; date in the future; description missing or too long; caller not permitted |

###### GetStoreExpenses

```js
GetStoreExpenses(StoreID : int, StartDate : date, EndDate : date, Category? : string)
```

| | |
| :---- | :---- |
| **Service** | Payment service |
| **Parameters** | `StoreID`: the store whose expenses are listed <br> `StartDate`, `EndDate`: the dates to list, at most two years apart <br> `Category`: limits the result to one category |
| **Permissions** | A manager or admin for the store; a super_admin |
| **Behavior** | 1. Searches the StoreExpense table for the store's expenses in the date range, filtered by `Category` if given <br> 2. Sorts them newest first <br> 3. Adds up the total for each category |
| **Returns** | A list of expenses (id, category, amount, description, date) and the total for each category and overall |
| **Errors** | Store not found; invalid date range; invalid category; caller not permitted |

##### Order completion service

The Order completion service decides when orders start and finishes them at the pickup cooler. It changes an order's status only by calling `UpdateOrder()` as the store system, so every rule in the status table still applies. Where a function needs to know how long an order will take, it uses the same estimate as `RequestRemake()`: the store's average make time over its last 50 counted orders, multiplied by the number of orders already `in_progress` at the store plus one.

###### AdvanceScheduledOrders

```js
AdvanceScheduledOrders()
```

| | |
| :---- | :---- |
| **Service** | Order completion service |
| **Parameters** | None |
| **Permissions** | Run by each store node once a minute for its own orders. Not exposed to the app. |
| **Behavior** | 1. Loads the store's orders with `startMethod` set to `scheduled_time` that are `scheduled` or `waiting_to_start` <br> 2. Works out each order's **start time**: `scheduledReadyTime` minus the estimated make time <br> 3. Moves each `scheduled` order whose start time is within the next 15 minutes to `waiting_to_start` <br> 4. Moves each `waiting_to_start` order whose start time has arrived to `in_progress`, if it is paid in full and has no refund waiting for review <br> 5. If an order cannot start because it is not paid in full, sends the user one Notification asking them to pay, and tries again on the next run. If it is still not paid 30 minutes after `scheduledReadyTime`, the order is canceled. |
| **Returns** | The ids of the orders moved to `waiting_to_start`, moved to `in_progress`, and canceled |
| **Errors** | None. An order that cannot be moved is skipped and tried again on the next run. |

###### ReportUserLocation

```js
ReportUserLocation(OrderID : int, Latitude : float, Longitude : float, PickupCode? : string)
```

| | |
| :---- | :---- |
| **Service** | Order completion service |
| **Parameters** | `OrderID`: the order waiting to start <br> `Latitude`, `Longitude`: the user's current location <br> `PickupCode`: required for general users |
| **Permissions** | The user who placed the order; a general user who gives the order's `PickupCode`. The app sends this at most once every 15 seconds; extra requests are rejected. |
| **Behavior** | 1. Searches for the order. Its `startMethod` must be `geolocation` and its status `waiting_to_start`. <br> 2. Works out the haversine distance from the location to the store's `latitude` and `longitude` <br> 3. If the user is within 500 yards, the order is paid in full, and it has no refund waiting for review, moves the order to `in_progress` <br> 4. The location is only used for this check. It is never saved to the database or written to logs. |
| **Returns** | The distance to the store, whether the order was started, and, if it was not, the reason (e.g., too far away, not paid in full) |
| **Errors** | Order not found; pickup code incorrect; order does not use geolocation or is not waiting to start; location invalid; too many requests; caller not permitted |

###### VerifyPickupCode

```js
VerifyPickupCode(StoreID : int, PickupCode : string)
```

| | |
| :---- | :---- |
| **Service** | Order completion service |
| **Parameters** | `StoreID`: the store whose cooler is being opened <br> `PickupCode`: the code typed at the cooler, or read from the order's QR code |
| **Permissions** | The store system, from the cooler's touchscreen or QR code reader. After 5 wrong codes in one minute, the touchscreen is locked for one minute, so codes cannot be guessed. |
| **Behavior** | 1. Searches the store's orders for one with this `pickupCode` and status `ready` <br> 2. Inside `transaction.atomic()`: <br> &nbsp;&nbsp;• calls `UpdateOrder(OrderID, Status = "picked_up")`, which sets `pickedUpAt` and frees the cooler <br> &nbsp;&nbsp;• sets the QRCode's `usedAt` <br> 3. Tells the store system which cooler (`coolerId`) to unlock |
| **Returns** | The cooler to unlock and the order's items, so the touchscreen can show what to take |
| **Errors** | Code not found or order not ready (the same message for both, so codes cannot be tested); touchscreen locked after too many wrong codes |

###### ExpireCoolerOrders

```js
ExpireCoolerOrders()
```

| | |
| :---- | :---- |
| **Service** | Order completion service |
| **Parameters** | None |
| **Permissions** | Run by each store node once a minute for its own coolers. Not exposed to the app. |
| **Behavior** | 1. Loads the store's PickupCoolers that are in use and how long each order has been waiting (from `occupiedSince`). The longest an order may wait is a store setting, starting at 2 hours; this value is still to be confirmed with the customer. <br> 2. When an order has waited half of that time, sends the user one pickup reminder Notification <br> 3. When an order has waited the whole time, moves it to `thrown_out` with `UpdateOrder()`, which frees the cooler, and sends the user a Notification that the order was thrown out <br> 4. Notifies the store's managers of each order thrown out, so staff can empty the cooler |
| **Returns** | The ids of the orders reminded and thrown out |
| **Errors** | None. A cooler that cannot be updated is skipped and tried again on the next run. |

###### GetNearbyStores

```js
GetNearbyStores(Latitude? : float, Longitude? : float, Limit : int = 10)
```

| | |
| :---- | :---- |
| **Service** | Order completion service |
| **Parameters** | `Latitude`, `Longitude`: the user's location; when left out, every active store is listed <br> `Limit`: the number of stores to return when a location is given (default 10, at most 50) |
| **Permissions** | Anyone, including general users |
| **Behavior** | 1. Loads the active stores. With a location, sorts them by haversine distance and keeps the nearest `Limit`. Without one, sorts them by name. <br> 2. For each store, works out whether it is open now from its StoreHours rows (as defined in `CreateOrder()`), and when it next opens if it is closed <br> 3. For each open store, adds the estimated time until an order started now would be ready. Each store node shares its estimate with its peers once a minute, so this does not need a request to every store. <br> 4. The location is only used to sort the stores. It is never saved. |
| **Returns** | A list of stores (id, name, address, latitude, longitude, distance in miles when a location is given, `isOpenNow`, next opening time, estimated ready time) |
| **Errors** | Location invalid (only one of latitude or longitude given, or out of range); limit out of range |

###### GetOrderStats

```js
GetOrderStats(StoreID? : int, StartDate : date, EndDate : date, GroupBy : string = "day")
```

| | |
| :---- | :---- |
| **Service** | Order completion service |
| **Parameters** | `StoreID`: the store to report on; when left out, every store the caller can see is included <br> `StartDate`, `EndDate`: the dates to report on, at most one year apart <br> `GroupBy`: `day` (default), `week`, or `month` |
| **Permissions** | A manager or admin for the store; a super_admin. Leaving out `StoreID` works as in `GetRevenueReport()`. |
| **Behavior** | 1. Loads the store's orders created in the date range <br> 2. Counts the orders by status, and counts free remakes (orders with an `originalOrderId`) as a share of picked-up orders <br> 3. Works out three times for each order that has the timestamps needed: **make time** (`readyAt − startedAt`), **cooler wait** (`pickedUpAt − readyAt`), and **total time** (`pickedUpAt − startedAt`). For each one, returns the average, the median, and the 90th percentile. <br> 4. For orders with a `scheduledReadyTime`, works out the share that were ready on time (`readyAt` at or before `scheduledReadyTime`) <br> 5. Counts orders by hour of the day, to show the store's busiest hours <br> 6. Groups everything by `GroupBy` and also returns the totals for the whole range |
| **Returns** | For each period and for the whole range: order counts by status, the remake count and rate, the thrown-out count, make time, cooler wait, and total time (average, median, 90th percentile), and the on-time rate for scheduled orders; plus the number of orders for each hour of the day |
| **Errors** | Store not found; invalid date range; invalid grouping; caller not permitted |

#### Soda Catalog Module

The Soda Catalog Module is split into the three services described in the High-Level Design: the Product service, the Customization service, and the Inventory service. As in the other modules, the caller's identity, role, and store scope come from their login token, not from values the app sends. Drinks and Ingredients are shared by all stores. Inventory is store-local data: each store's Inventory rows are written only by that store's node, and every write also adds a SyncOutbox row in the same transaction. An Inventory row's `quantity` is never set directly; it is the sum of its InventoryUsage rows, so changes from different nodes merge correctly.

An ingredient is **in stock** at a store when the store's Inventory row for it has a `quantity` greater than 0. A drink can be made at a store when, for every DrinkIngredient in the drink, the store's `quantity` of that ingredient is at least the DrinkIngredient's `amount`.

![Soda Catalog Module](misc/BackendUML/SodaCatalogModule.png)

##### Product service

###### GetMenu

```js
GetMenu(StoreID? : int, DrinkIDs? : int[])
```

| | |
| :---- | :---- |
| **Service** | Product service |
| **Parameters** | `StoreID`: the store the user is ordering from; when left out, availability is not checked <br> `DrinkIDs`: limits the result to these drinks; when left out, the whole menu is returned |
| **Permissions** | Anyone, including general users without an account |
| **Behavior** | 1. Searches the Drink table for drinks with `source = menu` and `isActive = true`. Seasonal drinks are only included when today is between `availableFrom` and `availableUntil`. If `DrinkIDs` is given, only those drinks are searched, and they may also be custom drinks. <br> 2. Loads each drink's DrinkIngredients and their Ingredients <br> 3. If `StoreID` is given, calls `CheckInventory()` for the store and marks each drink that cannot be made as unavailable. Unavailable drinks are still returned so the app can show them greyed out. <br> 4. Loads each drink's average rating and number of ratings from the Rating table |
| **Returns** | A list of Drinks (id, name, size, iceLevel, basePrice, isSeasonal, availableUntil, average rating, number of ratings, `isAvailable`) and, for each drink, its ingredients (ingredientId, name, category, amount, unit). `isAvailable` is only present when `StoreID` is given. |
| **Errors** | Store not found or inactive. Drink IDs that are not found or are inactive are left out of the result rather than causing an error. |

###### GetIngredients

```js
GetIngredients(StoreID? : int, Category? : string)
```

| | |
| :---- | :---- |
| **Service** | Product service |
| **Parameters** | `StoreID`: the store the user is ordering from; when left out, availability is not checked <br> `Category`: `soda`, `syrup`, `cream`, or `add-in`; when left out, every category is returned |
| **Permissions** | Anyone, including general users without an account |
| **Behavior** | 1. Searches the Ingredient table for ingredients with `isActive = true`, filtered by `Category` if given <br> 2. If `StoreID` is given, calls `CheckInventory()` for the store and marks each ingredient that is out of stock as unavailable |
| **Returns** | A list of Ingredients (id, name, category, unit, and `isAvailable` when `StoreID` is given), grouped by category. Used to build the drink creation screen and the preferences screen. |
| **Errors** | Store not found or inactive; invalid category |

##### Customization service

###### CreateCustomDrink

```js
CreateCustomDrink(Name? : string, Size : string, IceLevel : string, Ingredients : DrinkIngredient[], Source : string = "manual")
```

| | |
| :---- | :---- |
| **Service** | Customization service |
| **Parameters** | `Name`: an optional name for the drink; defaults to a name built from its soda and first syrup (e.g., "Coke + Vanilla") <br> `Size`: `small`, `medium`, or `large` <br> `IceLevel`: `none`, `light`, `medium`, or `heavy` <br> `Ingredients`: a list of (ingredientId, amount) pairs; must contain at least one soda <br> `Source`: `manual` (defaults) or `ai_generated` |
| **Permissions** | Anyone can create a `manual` drink. Only the AI Recommendation Module can create an `ai_generated` drink. |
| **Behavior** | 1. Checks that `Size` and `IceLevel` are valid, that every ingredient exists and is active, that each `amount` is greater than 0, that no ingredient is listed twice, and that at least one ingredient is a soda <br> 2. Inside `transaction.atomic()`, creates the Drink row with `source`, `size`, `iceLevel`, `isActive = true`, and `createdAt`. `createdByUserId` is set from the caller's login token, or null for general users. <br> 3. Calculates `basePrice` on the server from the drink's size and ingredients. Prices sent by the app are ignored. <br> 4. Creates a DrinkIngredient row for each ingredient <br> Stock is not checked here, since the drink may be ordered later or at another store. `CreateOrder()` checks stock when the drink is ordered. Drinks are never edited after they are created; to change a drink, the app creates a new one so past orders keep their original recipe. |
| **Returns** | The new Drink with its ingredients (same format as one entry of `GetMenu()`), or an error |
| **Errors** | Invalid size or ice level; ingredient not found or inactive; amount invalid; duplicate ingredient; no soda given; caller not permitted |

##### Inventory service

###### CheckInventory

```js
CheckInventory(StoreID : int, IngredientIDs? : int[], DrinkIDs? : int[])
```

| | |
| :---- | :---- |
| **Service** | Inventory service |
| **Parameters** | `StoreID`: the store whose stock is checked <br> `IngredientIDs`: limits the result to these ingredients; when left out, every ingredient the store stocks is checked <br> `DrinkIDs`: the drinks to check; when left out, every active menu drink is checked |
| **Permissions** | Anyone can see whether ingredients are in stock and whether drinks can be made. Quantities, threshold levels, and forecasts are only returned to a manager or admin for the store, a logistics_manager for the store's region, and a super_admin. |
| **Behavior** | 1. Searches the store's Inventory table for the requested ingredients. If the store belongs to another node, the request is sent to that store's node, or to a peer holding its backup copy if that node is offline. An ingredient with no Inventory row for the store counts as out of stock. <br> 2. Marks each ingredient as in stock or out of stock, and as low when `quantity` is at or below `thresholdLevel` <br> 3. Loads each requested drink's DrinkIngredients and marks each drink as able or unable to be made. A drink that cannot be made lists the ingredients it is missing. <br> 4. For staff callers, loads the store's SupplyForecast rows for the next 30 days and estimates the date each ingredient will run out by subtracting the predicted daily usage from the current `quantity` |
| **Returns** | For every caller: a list of ingredients (ingredientId, name, `inStock`) and a list of drinks (drinkId, `canBeMade`, missing ingredientIds). Drinks that cannot be made should be taken off the menu for this store. <br> For staff: each ingredient also includes `quantity`, `thresholdLevel`, `isLow`, `lastUpdated`, and `predictedRunOutDate` (null if no forecast exists or the ingredient is not expected to run out in the next 30 days). |
| **Errors** | Store not found or inactive; store node and its backups unreachable |

###### UpdateInventory

```js
UpdateInventory(StoreID? : int, IngredientID : int, ChangeAmount : float, Reason : string, OrderID? : int, ShipmentID? : int)
```

| | |
| :---- | :---- |
| **Service** | Inventory service |
| **Parameters** | `StoreID`: required for every reason except `shipment_in` and `shipment_out`, which take the location from the shipment; `IngredientID`: the ingredient whose stock changed <br> `ChangeAmount`: the change in the ingredient's unit; negative for usage, waste, and stock leaving a supply hub, positive for restocks and stock arriving at a store <br> `Reason`: `order`, `shipment_in`, `shipment_out`, `restock`, `waste`, or `correction` <br> `OrderID`: the order that used the stock; required when `Reason` is `order` <br> `ShipmentID`: the shipment the stock moved on; required when `Reason` is `shipment_in` or `shipment_out` |
| **Permissions** | `order`: only the Order service, when an order moves to `in_progress` (see `UpdateOrder()`). `shipment_out`: only the Inventory service, once per ShipmentItem when a Shipment from a supply hub moves to `in_transit` (see `UpdateShipmentStatus()`). `shipment_in`: only the Inventory service, once per ShipmentItem when a Shipment moves to `delivered`. Shipments from a local supplier have no hub, so they record only `shipment_in`. `restock`, `waste`, and `correction`: a manager or admin for the store, or a super_admin. |
| **Behavior** | 1. Searches for the Inventory row for the ingredient: at the shipment's store for `shipment_in`, at the shipment's supply hub for `shipment_out`, and at `StoreID` otherwise. For the shipment reasons, also checks that the shipment has a ShipmentItem for the ingredient. A `restock` or `shipment_in` for an ingredient the store does not stock yet creates the row with the ingredient's default `thresholdLevel`. <br> 2. Checks that `ChangeAmount` has the right sign for `Reason` (negative for `order`, `shipment_out`, and `waste`, positive for `shipment_in` and `restock`) <br> 3. Inside `transaction.atomic()`, adds an InventoryUsage row, recalculates `quantity` from the InventoryUsage rows, and sets `lastUpdated`. A `quantity` below 0 is stored as is (the store used more than was recorded) and is flagged for correction rather than rejected, so an order that is already being made is never stopped. <br> 4. Adds a SyncOutbox row for the Inventory and InventoryUsage changes in the same transaction <br> 5. If `quantity` dropped from above `thresholdLevel` to at or below it, sends a low stock Notification (with `inventoryId`) to the store's managers and admins. If it dropped to 0 or below, the Notification says the ingredient is out of stock and that drinks using it are off the menu. <br> 6. Writes an AuditLog entry for `correction` and `waste` changes |
| **Returns** | The updated Inventory row (ingredientId, quantity, thresholdLevel, isLow, lastUpdated), or an error |
| **Errors** | Store, ingredient, or shipment not found; invalid reason; change amount has the wrong sign or is 0; `OrderID` missing for `order`; `ShipmentID` missing for `shipment_in` or `shipment_out`; `StoreID` missing for the other reasons; ingredient not on the shipment; `shipment_out` for a shipment from a local supplier; inventory row not found (for anything other than `restock` and `shipment_in`); caller not permitted |

###### CheckForecastedShortages

```js
CheckForecastedShortages(StoreID : int, DaysAhead : int = 7)
```

| | |
| :---- | :---- |
| **Service** | Inventory service |
| **Parameters** | `StoreID`; `DaysAhead`: how far ahead to warn about shortages (defaults to 7 days) |
| **Permissions** | Run once a day by the store node for each of its stores. A manager or admin for the store, or a super_admin, can also run it from the manager dashboard. |
| **Behavior** | 1. Calls `CheckInventory()` for the store to get each ingredient's `quantity` and `predictedRunOutDate` <br> 2. Selects the ingredients whose `predictedRunOutDate` is within `DaysAhead` days and that have no Shipment for the store that is `planned` or `in transit` and arrives before that date <br> 3. Sends one low stock Notification to the store's managers and admins listing those ingredients and their predicted run-out dates. An ingredient that was already reported in the last 24 hours is not reported again. |
| **Returns** | The list of ingredients expected to run low (ingredientId, name, quantity, predictedRunOutDate) |
| **Errors** | Store not found; no forecast exists for the store (the Notification says forecasts are missing instead); caller not permitted |

###### CreateShipment

```js
CreateShipment(StoreID : int, ScheduledDate : date, Items : {IngredientID : int, Quantity : float}[], SupplyHubID? : int, LocalSupplierName? : string)
```

| | |
| :---- | :---- |
| **Service** | Inventory service |
| **Parameters** | `StoreID`: the store receiving the shipment <br> `ScheduledDate`: the day the shipment should arrive, in the store's local date <br> `Items`: the ingredients to send and the amount of each, in the ingredient's unit; more than 0 <br> `SupplyHubID`: the hub sending the shipment <br> `LocalSupplierName`: the local supplier sending the shipment, when no hub can cover it (UC-31). Exactly one of `SupplyHubID` and `LocalSupplierName` is given. |
| **Permissions** | A logistics_manager for the store's region; a super_admin. The supply hub node also calls it each night for its SupplySchedules, creating one shipment per store for the deliveries due the next day. It skips a schedule's delivery if a shipment from that hub to that store on that date already includes the ingredient. |
| **Behavior** | 1. Checks that the store, hub (if given), and ingredients exist and are active, that `Items` is not empty, and that no ingredient appears twice <br> 2. For a hub, checks that it is within 1,000 miles of the store, using the haversine distance between their `latitude` and `longitude`. A hub in another region may be used, as long as it is within the limit (UC-30). <br> 3. Checks that `ScheduledDate` is today or later in the store's time zone <br> 4. For a hub, checks each item against the hub's available stock: its Inventory `quantity` minus the items on its other `planned` shipments. Only the hub's region holds the hub's Inventory, so for a hub in another region this check is sent to the hub's node, or to a store in the hub's region if the hub is offline. A manual shipment that asks for more than is available is rejected. A scheduled shipment is still created, and the logistics managers for the store's region get a Notification (type `other`) listing the items that are short. <br> 5. Inside `transaction.atomic()`, creates the Shipment with `status` set to `planned` and a ShipmentItem for each item, and adds a SyncOutbox row. No stock moves until the shipment is set to `in_transit` (see `UpdateShipmentStatus()`). <br> 6. Writes an AuditLog entry for manual shipments |
| **Returns** | The Shipment (id, supplyHubId, localSupplierName, storeId, status, scheduledDate) with its ShipmentItems (ingredientId, quantity), the hub's distance from the store, and any items the hub is short on (scheduled shipments only) |
| **Errors** | Store, hub, or ingredient not found; both or neither of `SupplyHubID` and `LocalSupplierName` given; no items; ingredient listed twice; quantity is 0 or less; hub more than 1,000 miles from the store; scheduled date in the past; hub does not have enough stock (manual shipments only); caller not permitted |

###### UpdateShipmentStatus

```js
UpdateShipmentStatus(ShipmentID : int, Status : string)
```

| | |
| :---- | :---- |
| **Service** | Inventory service |
| **Parameters** | `ShipmentID`: the shipment to update <br> `Status`: `in_transit`, `delivered`, or `canceled` |
| **Permissions** | `in_transit` and `canceled`: a logistics_manager for the store's region or, for a shipment from a supply hub, the hub's region. `delivered`: a manager or admin for the receiving store, once the supplies have arrived. A super_admin can make any change. |
| **Behavior** | 1. Searches for the shipment in the caller's scoped Shipment table and loads its ShipmentItems. A logistics_manager's scope includes every shipment whose store or supply hub is in their region. <br> 2. Checks that the change is allowed: `planned` to `in_transit` or `canceled`, and `in_transit` to `delivered`. `delivered` and `canceled` are final. A shipment from a local supplier also goes through `in_transit`, which the logistics manager sets when the supplier sends it. <br> 3. Checks that the shipment has at least one ShipmentItem, unless it is being canceled <br> 4. Runs the change on a node that holds the stock it moves. `in_transit` from a supply hub runs on the hub's node, or on a store in the hub's region if the hub is offline, since only that region holds the hub's Inventory. `delivered` runs on the receiving store's node, or on a peer holding its backup copy. If the caller's node is not one of these, the request is sent there. Inside `transaction.atomic()`: <br> &nbsp;&nbsp;• sets `status`, and sets `deliveredAt` to now for `delivered` <br> &nbsp;&nbsp;• for `in_transit` from a supply hub, calls `UpdateInventory()` with `shipment_out` and minus the item's `quantity` for each ShipmentItem <br> &nbsp;&nbsp;• for `delivered`, calls `UpdateInventory()` with `shipment_in` and the item's `quantity` for each ShipmentItem <br> &nbsp;&nbsp;• adds a SyncOutbox row for the Shipment <br> If any `UpdateInventory()` call fails, the whole change is rolled back. <br> 5. For `in_transit`, sends a Notification (type `other`, with `storeId`) to the store's managers and admins saying the shipment is on its way and must be confirmed when it arrives <br> 6. Writes an AuditLog entry with the old and new status |
| **Returns** | The Shipment (id, supplyHubId, localSupplierName, storeId, status, scheduledDate, deliveredAt) with its ShipmentItems (ingredientId, quantity), or an error |
| **Errors** | Shipment not found; invalid status; change not allowed from the current status; shipment has no items; caller not permitted |

#### AI Recommendation Module

The AI Recommendation Module is split into the two components described in the High-Level Design: the Data Analysis service and the AI Model. As in the other modules, the caller's identity and role come from their login token, not from values the app sends. The module does not own the Ingredient, Drink, or Inventory tables. It reads them through the Soda Catalog Module (`GetIngredients()`, `CheckInventory()`), so the rules for what counts as "in stock" are defined in one place.

The AI Model chooses ingredients by flavor, using a **flavor profile** for each ingredient. A flavor profile is a set of tags that say what the ingredient tastes like (its `flavor` tags), and which syrup and soda flavors it goes well with (its `pairs_with_syrup` and `pairs_with_soda` tags). In the current codebase this data is kept in the `type` and `best-match-*` columns of `Sodas.csv`, `Syrups.csv`, and `AddIns.csv`. How flavor profiles are stored is left to the database design. This module only requires that it can look up an ingredient's flavor profile by `ingredientId` rather than by name, so that renaming an ingredient or adding one to the catalog cannot silently break the match. The module never writes flavor data while handling a request; all similarity calculations are done in memory, so two requests at the same time cannot interfere with each other.

Two terms are used throughout this module:

* **Similarity** between two sets of tags is the cosine similarity of their tag vectors (the same method `drinkAI.py` uses with `CountVectorizer`). The tag vectors are built once when the service starts and rebuilt whenever a flavor profile changes.
* **Counted orders** are orders that started being made (`startedAt` is set). Canceled orders are not counted, since their drinks were never made.

![AI Recommendation Module](misc/BackendUML/AIRecommendationModule.png)

##### AI Model

###### GetAvailableOptions

```js
GetAvailableOptions(StoreID : int, UserID? : int, Categories? : string[])
```

| | |
| :---- | :---- |
| **Service** | AI Model |
| **Parameters** | `StoreID`: the store the drink will be ordered from <br> `UserID`: the user the drink is being generated for; left out for general users <br> `Categories`: limits the result to these categories (`soda`, `syrup`, `cream`, `add-in`); when left out, every category is returned |
| **Permissions** | Called only by other AI Recommendation Module functions (e.g., `GenerateDrink()`); it is not exposed to the app. The app uses `GetIngredients()` to build its own screens. |
| **Behavior** | 1. Calls `GetIngredients(StoreID, Categories)` to get the active ingredients and whether each one is in stock at the store. Only drink ingredients are returned, so physical supplies such as cups, lids, and straws are never offered. <br> 2. Removes every ingredient that is out of stock. "Out of stock" uses the Soda Catalog Module's definition (`quantity` is 0 or less). Ingredients that are low but not out are kept. <br> 3. If `UserID` is given, loads the user's Preference rows. Ingredients the user dislikes are removed, since the AI must never suggest them. Ingredients the user likes are marked as liked. <br> 4. Loads the flavor profile for each remaining ingredient. An ingredient with no flavor profile is left out, since the AI cannot place it in a drink, and a warning is logged so the profile can be added. <br> 5. Checks that the result contains at least one soda and one syrup, since every generated drink needs both |
| **Returns** | The available ingredients grouped by category. Each one has ingredientId, name, unit, `isLiked` (only when `UserID` is given), and its flavor profile. Quantities and threshold levels are never returned, since this data is used to build drinks for customers. |
| **Errors** | Store not found or inactive; user not found; not enough ingredients in stock to build a drink (no soda or no syrup available) |

###### GetTasteProfile

```js
GetTasteProfile(UserID : int)
```

| | |
| :---- | :---- |
| **Service** | AI Model |
| **Parameters** | `UserID`: the user whose tastes are summarized |
| **Permissions** | Other AI Recommendation Module functions; the user themselves. Admins and managers cannot view it, since it is built from the user's personal history and is not needed to run a store. |
| **Behavior** | 1. Loads the user's Preference, FavoriteDrink, and Rating rows, and their counted orders from the last 180 days through `GetOrderHistory()` <br> 2. Gives each ingredient a score by adding up the following, using the ingredients of each drink involved: <br> &nbsp;&nbsp;• a `like` preference: +3 <br> &nbsp;&nbsp;• each favorite drink containing it: +3 <br> &nbsp;&nbsp;• each rated drink containing it: +2 for 5 stars, +1 for 4, 0 for 3, −1 for 2, −2 for 0 or 1 <br> &nbsp;&nbsp;• each counted order containing it: +1, halved for every 60 days since the order <br> These weights are starting values to be tuned once real data is available. <br> 3. Ingredients the user dislikes are not scored. They are put in a separate `excluded` list, so callers can never suggest them no matter how high their score would be. <br> 4. Turns ingredient scores into flavor scores by adding each ingredient's score to each of its `flavor` tags <br> 5. Counts the number of preferences, favorites, ratings, and orders used. If there are fewer than 3 in total, the profile is marked as a cold start so callers know to fall back on popular choices. <br> The profile is calculated each time it is requested and is not stored, so it is always current and deleting a user leaves no profile behind. |
| **Returns** | `ingredientScores` (ingredientId, score), sorted highest first; `flavorScores` (tag, score); `excluded` (ingredientIds the user dislikes); `triedIngredientIds` (ingredients in any of the user's counted orders); `isColdStart` |
| **Errors** | User not found; caller not permitted |

###### GenerateDrink

```js
GenerateDrink(StoreID : int, UserID? : int, Size : string = "medium", IceLevel : string = "medium")
```

| | |
| :---- | :---- |
| **Service** | AI Model |
| **Parameters** | `StoreID`: the store the drink will be ordered from <br> `UserID`: the user the drink is for; left out for general users <br> `Size`: `small`, `medium` (default), or `large` <br> `IceLevel`: `none`, `light`, `medium` (default), or `heavy` |
| **Permissions** | Anyone, including general users. If `UserID` is given, it must match the caller's login token. Limited to 10 requests per minute for each user (or each IP address for general users), since each request creates a Drink row. |
| **Behavior** | 1. Calls `GetAvailableOptions(StoreID, UserID)` <br> 2. Chooses the **seed flavors** the drink is built around: <br> &nbsp;&nbsp;• account users: calls `GetTasteProfile(UserID)` and uses the user's top-scoring syrups and their `flavorScores` <br> &nbsp;&nbsp;• general users, or account users whose profile is a cold start: calls `GetPopularIngredients(StoreID)` for the last 30 days and uses the top syrups. This replaces the hardcoded list of flavors in `views.py`. <br> 3. **Syrups:** chooses 1 or 2 different syrups. The first is chosen at random from the seed syrups, weighted by score. The second is chosen at random from the 5 available syrups most similar to the first. For account users, there is a 1 in 3 chance that the second syrup is one they have never ordered (not in `triedIngredientIds`), so they can find new favorites. <br> 4. **Soda:** compares the combined `flavor` tags of the chosen syrups with each available soda's `pairs_with_syrup` tags. If the user likes any available sodas, the one that matches best is used. Otherwise, one of the 5 best-matching sodas is chosen at random. <br> 5. **Add-ins and creams:** chooses 0 to 2 different add-ins or creams whose `pairs_with_syrup` tags match the syrups and whose `pairs_with_soda` tags match the soda. Ingredients the user likes are chosen first. <br> 6. Sets each ingredient's amount from the standard serving amount for its category and the drink's `Size`, kept in the AI module's configuration <br> 7. Builds a name from the soda and syrups (e.g., "Dr. Pepper + Coconut + Vanilla") and calls `CreateCustomDrink(Name, Size, IceLevel, Ingredients, Source = "ai_generated")`. `CreateCustomDrink()` sets the price and `createdByUserId`. <br> If any step has nothing to choose from, the step is retried with the next-best seed syrup, up to 3 times. AI-generated drinks that are never ordered or favorited are deleted by a nightly cleanup job after 7 days, so pressing the button repeatedly does not fill the Drink table. |
| **Returns** | The new Drink with its ingredients (same format as `CreateCustomDrink()`), plus a short `reason` the app can show (e.g., "Built around Vanilla, which you like" or "Built around Mango, popular at this store this month") |
| **Errors** | Any error from `GetAvailableOptions()`; invalid size or ice level; no drink could be generated after 3 tries; too many requests; caller not permitted |

###### GetRecommendations

```js
GetRecommendations(UserID : int, StoreID : int, Limit : int = 5)
```

| | |
| :---- | :---- |
| **Service** | AI Model |
| **Parameters** | `UserID`: the user to recommend drinks to <br> `StoreID`: the store the user is ordering from <br> `Limit`: the number of drinks to return (default 5, at most 20) |
| **Permissions** | The user themselves |
| **Behavior** | 1. Calls `GetTasteProfile(UserID)` <br> 2. Collects the candidate drinks: every available drink from `GetMenu(StoreID)`, the user's favorites from `GetFavoriteDrinks()`, and the drinks from the user's counted orders. Each drink appears once. <br> 3. Calls `CheckInventory(StoreID, DrinkIDs)` and removes drinks the store cannot make. Also removes inactive drinks, drinks containing an `excluded` ingredient, and drinks the user rated 2 stars or lower. <br> 4. Gives each remaining drink a score: the sum of its ingredients' scores, plus its tags' `flavorScores`, plus 1 point for each star of its average rating above 3. Drinks the user ordered in the last 3 days lose 3 points, so the list does not keep showing the same drink. <br> 5. If the profile is a cold start, the drinks are ranked by `GetDrinkTrends(StoreID)` for the last 30 days instead <br> 6. Returns the `Limit` highest-scoring drinks, with no more than half of them being drinks the user has ordered before |
| **Returns** | A list of Drinks (same format as `GetMenu()`), each with a `reason` (e.g., "Because you like Vanilla", "One of your favorites", "Popular at this store") |
| **Errors** | User not found; store not found or inactive; caller not permitted. Having no drinks to recommend is not an error; an empty list is returned. |

##### Data Analysis service

Both functions in this service report on counted orders. For a single store, the query runs on that store's node. For a region or the whole company, the query is sent to each relevant store node and the results are combined, as described under Cross-Store Reporting in the High-Level Design. Results for past days do not change, so they may be cached for one hour.

###### GetPopularIngredients

```js
GetPopularIngredients(StoreID? : int, StartDate : date, EndDate : date, Category? : string, Limit : int = 10)
```

| | |
| :---- | :---- |
| **Service** | Data Analysis service |
| **Parameters** | `StoreID`: the store to report on; when left out, every store the caller can see is included <br> `StartDate`, `EndDate`: the dates to report on, at most one year apart <br> `Category`: limits the result to one category (`soda`, `syrup`, `cream`, `add-in`) <br> `Limit`: the number of ingredients to return (default 10, at most 100) |
| **Permissions** | Other AI Recommendation Module functions, which only receive ingredientIds and ranks. A manager or admin for the store; a logistics_manager for the store's region; a super_admin. Leaving out `StoreID` covers the caller's stores, the caller's region (logistics_manager), or every store (super_admin). |
| **Behavior** | 1. Sums the InventoryUsage rows with reason `order` in the date range, for each ingredient. This is the amount actually used, including drinks that were later thrown out, which is what stock planning needs. <br> 2. Counts the counted orders in the date range that contain each ingredient, through OrderItem and DrinkIngredient. This shows how many customers chose it. <br> 3. Calculates each ingredient's share of all orders, and its change in order count compared with the same number of days just before `StartDate` <br> 4. Ranks the ingredients by order count, filtered by `Category` if given |
| **Returns** | A list of ingredients (ingredientId, name, category, rank, totalUsed with its unit, orderCount, share of orders, change from the previous period). Other AI functions receive only ingredientId and rank. |
| **Errors** | Store not found; invalid date range; invalid category; caller not permitted |

###### GetDrinkTrends

```js
GetDrinkTrends(StoreID? : int, StartDate : date, EndDate : date, SortBy : string = "orders", Limit : int = 10)
```

| | |
| :---- | :---- |
| **Service** | Data Analysis service |
| **Parameters** | `StoreID`: the store to report on; when left out, every store the caller can see is included <br> `StartDate`, `EndDate`: the dates to report on, at most one year apart <br> `SortBy`: `orders`, `rating`, or `revenue` <br> `Limit`: the number of drinks to return (default 10, at most 100) |
| **Permissions** | Other AI Recommendation Module functions; a manager or admin for the store; a logistics_manager for the store's region; a super_admin. Leaving out `StoreID` works as in `GetPopularIngredients()`. |
| **Behavior** | 1. Adds up the `quantity` and `quantity × unitPrice` of the OrderItems in the counted orders in the date range, for each drink. Free remake orders are left out, so a drink is not counted twice. <br> 2. Loads each drink's average rating and number of ratings from Rating rows created in the date range. When `SortBy` is `rating`, drinks with fewer than 5 ratings are left out, so one 5-star rating cannot top the list. <br> 3. Menu drinks are listed one by one. Custom drinks are usually ordered only once each, so they are combined into two summary rows, "Custom drinks" and "AI-generated drinks". These rows show how often customers build their own drinks instead of ordering from the menu. <br> 4. Ranks the drinks by `SortBy` |
| **Returns** | A list of drinks (drinkId, name, rank, quantity ordered, revenue, average rating, number of ratings) and the two summary rows for custom and AI-generated drinks |
| **Errors** | Store not found; invalid date range; invalid sort; caller not permitted |

#### AI Chatbot Module

The AI Chatbot Module is split into the three components described in the High-Level Design: the Chatbot service, the Refund service, and the Remake service. This section covers the support ticket functions of the Chatbot service, which managers use to view and resolve tickets, and the Refund and Remake services. The Chatbot service only calls the Refund and Remake services after the user has confirmed in the conversation that they want a refund or a remake, and it passes the conversation's SupportTicket so the request and the chat stay together. The app may also call them directly (e.g., from an order's page), in which case a new SupportTicket is created. As in the other modules, the caller's identity and role come from their login token, not from values the app or the language model sends. The language model never decides whether an order is eligible; these functions check it on the server.

Refunds and remakes change store-local data (Orders, Payments, Refunds), so each write is made on the store node that owns the order and adds a SyncOutbox row in the same transaction, as in the Order Management Module.

* A **refund** is only possible while the order's drinks have not started being made (`startedAt` is null). The chatbot never issues a refund itself; a manager or admin for the order's store must approve it. While a refund is waiting for review, the order is **on hold** and cannot move to `in_progress`, so the drinks are not made while the manager decides. The user can still cancel the order at any time, which refunds it automatically (see `UpdateOrder()`) and closes the request.
* A **remake** is offered once the drinks have been made. It is a free order at the same store, linked to the original order through `originalOrderId`.

![AI Chatbot Module](misc/BackendUML/AIChatbotModule.png)

##### Chatbot service

###### GetSupportTickets

```js
GetSupportTickets(StoreID? : int, TicketID? : int, Types? : string[], Statuses? : string[], StartDate? : date, EndDate? : date)
```

| | |
| :---- | :---- |
| **Service** | Chatbot service |
| **Parameters** | `StoreID`: the store whose tickets are listed; when left out, every store the caller can see is included <br> `TicketID`: returns only this ticket, with every message in it <br> `Types`: limits the result to these types (`complaint`, `refund request`, `remake request`) <br> `Statuses`: limits the result to these statuses; when left out, tickets that are `open` or `escalated to a human` are returned <br> `StartDate`, `EndDate`: limits the result to tickets opened in this range |
| **Permissions** | A manager or admin for the ticket's store; a super_admin |
| **Behavior** | 1. Searches the caller's scoped SupportTicket table, filtered by the parameters given <br> 2. Loads each ticket's order and rating, if any, and its most recent ChatMessage. When `TicketID` is given, loads every ChatMessage in the ticket. <br> 3. Sorts the tickets with `escalated to a human` first, then oldest first, so the tickets waiting longest are seen first |
| **Returns** | A list of tickets (id, type, status, storeId, orderId, ratingId with its stars, the user's username, resolvedByUserId, createdAt) and each ticket's latest message, or every message (sender, message, createdAt) when `TicketID` is given. The user's email is never returned. |
| **Errors** | Store or ticket not found; invalid type or status; invalid date range; caller not permitted |

###### ResolveSupportTicket

```js
ResolveSupportTicket(TicketID : int, Notes? : string)
```

| | |
| :---- | :---- |
| **Service** | Chatbot service |
| **Parameters** | `TicketID`: the ticket to resolve <br> `Notes`: a message to the user explaining how the issue was handled, at most 1,000 characters |
| **Permissions** | A manager or admin for the ticket's store; a super_admin |
| **Behavior** | 1. Searches for the ticket in the caller's scoped SupportTicket table. It must not already be resolved. <br> 2. A `refund request` ticket whose Refund is still `requested` cannot be resolved here, so a refund is never closed without being approved or denied; `ReviewRefund()` is used instead. <br> 3. Inside `transaction.atomic()`, adds `Notes` (if given) as a ChatMessage from staff, sets the ticket to `resolved` with `resolvedByUserId` set to the caller, and adds a SyncOutbox row <br> 4. If the ticket has a user, sends them a Notification that their request was resolved |
| **Returns** | The updated ticket (same format as `GetSupportTickets()`) |
| **Errors** | Ticket not found; ticket already resolved; refund still waiting for review; notes too long; caller not permitted |

##### Refund service

###### RequestRefund

```js
RequestRefund(OrderID : int, Reason : string, PickupCode? : string, TicketID? : int)
```

| | |
| :---- | :---- |
| **Service** | Refund service |
| **Parameters** | `OrderID`: the order to refund <br> `Reason`: the user's explanation, collected by the chatbot; 1 to 500 characters <br> `PickupCode`: required for general users, who have no login token to prove the order is theirs <br> `TicketID`: the chatbot conversation's SupportTicket; when left out, a new ticket is created |
| **Permissions** | The user who placed the order; a general user who gives the order's `PickupCode`. The Chatbot service calls this with the user's login token, never its own. |
| **Behavior** | 1. Searches for the order in the caller's scoped Order table, as in `GetOrderInfo()` <br> 2. Checks that the order can be refunded: `startedAt` is null, the status is `scheduled` or `waiting_to_start`, and it is not a free remake (`totalPrice` is 0). If the drinks have started being made, returns `remake_offered` so the chatbot can explain that the order cannot be refunded and offer `RequestRemake()` instead. <br> 3. Loads the order's Payments. At least one must be successful; if the only payments are queued or pending, there is nothing to refund yet and the user is told to cancel the order instead. <br> 4. Checks that the order has no Refund that is already `requested` <br> 5. Inside `transaction.atomic()`: <br> &nbsp;&nbsp;• creates a Refund row with status `requested` for each successful Payment, for the payment's `amount` minus anything already refunded from it. Refunds are always for the full remaining amount, since none of the order's drinks have been made. <br> &nbsp;&nbsp;• uses the SupportTicket from `TicketID` (which must belong to the caller and be open) or creates one, and sets its `type` to `refund request`, its `orderId` and `storeId` to the order's, and its status to `escalated to a human` <br> &nbsp;&nbsp;• adds `Reason` to the ticket as a ChatMessage from the user <br> &nbsp;&nbsp;• adds a SyncOutbox row for the Refunds and the ticket <br> 6. Sends a Notification (with `storeId` and `orderId`) to each manager and admin for the order's store, saying a refund is waiting for review <br> 7. Sends the user an order update Notification saying the order is on hold until the store reviews the request |
| **Returns** | The ticket id, the requested Refunds (id, paymentId, amount, status), and the total amount requested; or `remake_offered` with the order's status (step 2) |
| **Errors** | Order not found; pickup code incorrect; order already started (returned as `remake_offered`); order is a free remake; order canceled, picked up, or thrown out; no successful payment; refund already requested; ticket not found, closed, or not the caller's; reason missing or too long; caller not permitted |

###### GetRefundRequests

```js
GetRefundRequests(StoreID? : int, Status : string = "requested")
```

| | |
| :---- | :---- |
| **Service** | Refund service |
| **Parameters** | `StoreID`: the store to list requests for; when left out, every store the caller can see is included <br> `Status`: `requested` (default), `approved`, `denied`, `completed`, or `all` |
| **Permissions** | A manager or admin for the store; a super_admin. Leaving out `StoreID` covers the caller's stores (manager, admin) or every store (super_admin). |
| **Behavior** | 1. Searches the caller's scoped Refund table, through Payment and Order, for refunds with the given `Status` <br> 2. Groups them by order and loads each order's SupportTicket and its ChatMessages <br> 3. Sorts the oldest request first, so requests for orders that are scheduled soonest can be seen first |
| **Returns** | A list of requests, one for each order: the order (id, status, scheduledReadyTime, totalPrice, createdAt), the Refunds (id, paymentId, amount, paymentMethod, status, createdAt), the total requested, and the ticket (id, status, the user's reason, and its messages). Card details and the user's email are never returned. |
| **Errors** | Store not found; invalid status; caller not permitted |

###### ReviewRefund

```js
ReviewRefund(OrderID : int, Approve : bool, Notes? : string)
```

| | |
| :---- | :---- |
| **Service** | Refund service |
| **Parameters** | `OrderID`: the order whose refund request is being reviewed <br> `Approve`: true to approve the refund, false to deny it <br> `Notes`: a message to the user explaining the decision; required when denying, at most 500 characters |
| **Permissions** | A manager or admin for the order's store; a super_admin |
| **Behavior** | 1. Searches for the order in the caller's scoped Order table and loads its Refunds with status `requested`. There must be at least one. <br> 2. **Approve:** inside `transaction.atomic()`, with the order row locked (`select_for_update()`) so it cannot start at the same moment: <br> &nbsp;&nbsp;• checks again that `startedAt` is null <br> &nbsp;&nbsp;• sets each `requested` Refund to `approved` <br> &nbsp;&nbsp;• calls `UpdateOrder(OrderID, Status = "canceled")`. The Payment service uses the approved Refund rows rather than creating new ones: card payments are refunded through Stripe, and loyalty point payments are returned as a PointsTransaction of type `refunded`. Each Refund is set to `completed` once Stripe confirms it. If Stripe fails, the Refund stays `approved` and the Payment service retries it. <br> 3. **Deny:** inside `transaction.atomic()`, sets each `requested` Refund to `denied`. The hold is lifted and the order continues as normal. <br> 4. In both cases: adds `Notes` (if given) to the ticket as a ChatMessage from staff, sets the ticket to `resolved` with `resolvedByUserId` set to the caller, and adds a SyncOutbox row for the changes <br> 5. Writes an AuditLog entry (`refund approved` or `refund denied`, entity type Refund) with the amounts and the caller <br> 6. Sends the user an order update Notification with the decision and, when approved, the amount refunded |
| **Returns** | The updated Refunds (id, paymentId, amount, status), the order's new status, and the ticket id |
| **Errors** | Order not found; no refund waiting for review; order already started (the request is denied automatically, and the user is told a remake is available instead); notes missing when denying, or too long; caller not permitted |

##### Remake service

###### RequestRemake

```js
RequestRemake(OrderID : int, OrderItemIDs? : int[], Reason : string, StartMethod : string = "start_button", ScheduledReadyTime? : datetime, PickupCode? : string, TicketID? : int)
```

| | |
| :---- | :---- |
| **Service** | Remake service |
| **Parameters** | `OrderID`: the original order <br> `OrderItemIDs`: the items to remake; when left out, every item in the order is remade. Each item is remade with its original quantity. <br> `Reason`: what was wrong with the drink, collected by the chatbot; 1 to 500 characters <br> `StartMethod`, `ScheduledReadyTime`: when the remake should be made, as in `CreateOrder()`. Defaults to `start_button`, so the remake starts when the user arrives. <br> `PickupCode`: required for general users <br> `TicketID`: the chatbot conversation's SupportTicket; when left out, a new ticket is created |
| **Permissions** | The user who placed the order; a general user who gives the order's `PickupCode`; staff for the original order's store. The Chatbot service calls this with the user's login token, never its own. |
| **Behavior** | 1. Searches for the order in the caller's scoped Order table, as in `GetOrderInfo()` <br> 2. Checks that the order can be remade: its status is `picked_up`, it was picked up within the last 24 hours (a starting value to be tuned), it is not itself a remake, and it has not already been remade (no Order has it as `originalOrderId`). If the order has not started yet, returns `refund_offered` so the chatbot can offer `RequestRefund()` instead. A remake that is not allowed is passed to a human: the ticket is set to `escalated to a human` and the store's managers are notified. <br> 3. Checks that every id in `OrderItemIDs` belongs to the order <br> 4. Calls `CreateOrder(UserID, StoreID, Items, StartMethod, ScheduledReadyTime, OriginalOrderID = OrderID)` with the original order's user and store and the chosen items' (drinkId, quantity). The remake is always made at the same store. `CreateOrder()` checks the store is open and has stock, and sets `totalPrice` to 0. <br> 5. Uses the SupportTicket from `TicketID` (which must belong to the caller and be open) or creates one, sets its `type` to `remake request` and its `orderId` and `storeId` to the original order's, adds `Reason` as a ChatMessage from the user, and sets it to `resolved` <br> 6. Estimates when the remake will be ready. For `scheduled_time`, this is `ScheduledReadyTime`. Otherwise, it is the store's average make time (`readyAt` − `startedAt` over its last 50 counted orders) multiplied by the number of orders already `in_progress` at the store plus one, counted from when the remake starts. <br> 7. Writes an AuditLog entry (`remake created`, entity type Order) with the original and new order ids, so managers can see how often drinks are remade |
| **Returns** | The new remake Order (see `GetOrderInfo()`), including its `pickupCode` and QR code, the estimated ready time (or how long after starting it will be ready), and the ticket id; or `refund_offered` with the order's status (step 2) |
| **Errors** | Order not found; pickup code incorrect; order not picked up yet (returned as `refund_offered` if not started); remake window passed; order is a remake; order already remade; item not in the order; any error from `CreateOrder()` (e.g., ingredient out of stock, store closed); ticket not found, closed, or not the caller's; reason missing or too long; caller not permitted |

#### Machine Maintenance Module

The Machine Maintenance Module is split into the three components described in the High-Level Design: the Status service, the Schedule service, and the Notification service. As in the other modules, the caller's identity, role, and store scope come from their login token, not from values the app sends. "Repair staff for the store" means the store is one of the repair staff member's StaffAssignment stores. Only repair staff and the machine itself (reporting through its store system, which signs its requests with the store's key) can change a machine's status. Managers and admins can view machine status but not change it.

Machines and their status logs are store-local data. Each machine is written only by its store's node, and every write adds a SyncOutbox row in the same transaction. MaintenanceSchedule rows are kept with their machine's store in the same way. Requests that cover several stores (e.g., a repair staff member's whole assignment) are sent to each store's node and the results are combined, as in the Data Analysis service.

**Status rules.** Every status change, whether made by `SetMachineStatus()`, a CSV import, or an automatic shutdown, applies these rules:

| Status | Can fill orders | Effect when recorded |
| :---- | :---- | :---- |
| `normal` | Yes, unless shut down | Clears `statusTimerStartedAt`. A machine that has been shut down stays shut down; only `repair-end` clears it. |
| `repair-start` | No | Servicing has started and the machine is offline |
| `repair-end` | Yes | Allowed only after `repair-start`. Sets `lastServicedAt`, clears `isShutDown` and `statusTimerStartedAt`, resets `serviceDueBy` to `lastServicedAt + maxServiceInterval`, and completes the machine's open MaintenanceSchedule visit (sets `completedAt`). |
| `warning` | Yes, until `maxWarningDuration` runs out | Sets `statusTimerStartedAt` if the machine was not already in warning, and schedules the automatic shutdown (see `EnforceWarningShutdowns()`) |
| `error` | Yes | Sets `serviceDueBy` to one week after the status was recorded, if that is earlier |
| `out-of-order` | No | None |
| `schedule-service` | Yes | Sets `serviceDueBy` to one month after the status was recorded, if that is earlier |

`serviceDueBy` only moves later after a `repair-end`. Changing the status of a machine with an `error` back to `normal`, for example, does not remove its one-week deadline, so a status change cannot hide a missed repair. Whenever `serviceDueBy` changes and the machine has no open MaintenanceSchedule visit, a visit is created for `serviceDueBy`. It is assigned to the repair staff member for the store with the fewest open visits.

![Machine Maintenance Module](misc/BackendUML/MachineMaintenanceModule.png)

##### Status service

###### GetMachineStatuses

```js
GetMachineStatuses(StoreID? : int, Statuses? : string[], DueWithinDays? : int)
```

| | |
| :---- | :---- |
| **Service** | Status service |
| **Parameters** | `StoreID`: the store whose machines are listed; when left out, every store the caller can see is included <br> `Statuses`: limits the result to machines with these statuses <br> `DueWithinDays`: limits the result to machines whose `serviceDueBy` is within this many days, including overdue machines |
| **Permissions** | Repair staff for the store; a manager or admin for the store; a super_admin. Leaving out `StoreID` covers the caller's stores, or every store (super_admin). |
| **Behavior** | 1. Searches the caller's scoped Machine table, filtered by `StoreID`, `Statuses`, and `DueWithinDays` if given <br> 2. For each machine, works out whether it can fill orders (see the status rules), whether it is overdue (`serviceDueBy` has passed), and, for machines in warning, how much warning time is left <br> 3. Loads each machine's open MaintenanceSchedule visit, if any <br> 4. Sorts the machines by priority: shut down or `out-of-order` first, then overdue, then by `serviceDueBy` |
| **Returns** | A list of machines (id, storeId, store name and address, machineType, status, statusRecordedAt, `canFillOrders`, isShutDown, serviceDueBy, `isOverdue`, lastServicedAt, operationalSince, warning time left) and each machine's open visit (id, scheduledDate, assignedToUserId) |
| **Errors** | Store not found; invalid status; caller not permitted |

###### SetMachineStatus

```js
SetMachineStatus(MachineID : int, Status : string, Notes? : string)
```

| | |
| :---- | :---- |
| **Service** | Status service |
| **Parameters** | `MachineID`: the machine whose status changed <br> `Status`: one of the seven statuses <br> `Notes`: what was found or done, at most 1,000 characters; required for `repair-end` when sent by repair staff |
| **Permissions** | Repair staff for the machine's store; the machine itself, through its store system. Managers, admins, and super_admins cannot change a machine's status. |
| **Behavior** | 1. Searches for the machine in the caller's scoped Machine table <br> 2. Checks that the status is valid and that `repair-end` follows `repair-start` <br> 3. Inside `transaction.atomic()`, with the machine row locked (`select_for_update()`) so the automatic shutdown cannot run at the same moment: <br> &nbsp;&nbsp;• sets `status` and `statusRecordedAt`, and applies the status rules <br> &nbsp;&nbsp;• adds a MachineStatusLog row with the previous and new status, `source` (`repair staff` or `machine`), and `changedByUserId` (null for the machine) <br> &nbsp;&nbsp;• for `repair-end`, saves `Notes` on the completed MaintenanceSchedule visit <br> &nbsp;&nbsp;• adds a SyncOutbox row for the machine, the log entry, and any visit that changed <br> 4. For `warning`, `error`, and `out-of-order`, sends a machine warning Notification (with `storeId` and `machineId`) to each manager for the store and each repair staff member for the store. A machine reporting the same status again does not send a new notification. |
| **Returns** | The updated machine (same format as `GetMachineStatuses()`) |
| **Errors** | Machine not found; invalid status; `repair-end` without `repair-start`; notes missing for `repair-end`, or too long; caller not permitted |

###### EnforceWarningShutdowns

```js
EnforceWarningShutdowns(MachineID? : int)
```

| | |
| :---- | :---- |
| **Service** | Status service |
| **Parameters** | `MachineID`: the machine to check; when left out, every machine at the store is checked |
| **Permissions** | Run only by the store node. Not exposed to the app. |
| **Behavior** | 1. When a machine enters `warning`, a task (e.g., a Celery task with an `eta`) is scheduled for `statusTimerStartedAt + maxWarningDuration` with the machine's id, so the shutdown happens as soon as the time runs out. A sweep of every machine also runs once a minute, in case a task is lost or the node restarts. <br> 2. For each machine checked, inside `transaction.atomic()` with the machine row locked: if the machine is still in `warning`, is not shut down, and its warning time has run out, sets `isShutDown` to true and adds a MachineStatusLog row with `source` set to `automatic shutdown`. A machine that left `warning` before the time ran out is skipped. <br> 3. Adds a SyncOutbox row for each machine shut down <br> 4. Sends a machine warning Notification to each manager and repair staff member for the store, saying the machine has been shut down and needs service |
| **Returns** | The ids of the machines that were shut down |
| **Errors** | Machine not found. A machine that does not need shutting down is not an error. |

##### Schedule service

###### GetMaintenanceSchedule

```js
GetMaintenanceSchedule(StoreID? : int, AssignedToUserID? : int, StartDate? : date, EndDate? : date, IncludeCompleted : bool = false)
```

| | |
| :---- | :---- |
| **Service** | Schedule service |
| **Parameters** | `StoreID`: the store to list visits for; when left out, every store the caller can see is included <br> `AssignedToUserID`: limits the result to one repair staff member's visits <br> `StartDate`, `EndDate`: limits the result to visits scheduled in this range. Overdue visits are always included. <br> `IncludeCompleted`: also returns completed visits, for the machine's history |
| **Permissions** | Repair staff for the store; a manager or admin for the store; a super_admin |
| **Behavior** | 1. Searches the caller's scoped MaintenanceSchedule table, filtered by the parameters given <br> 2. Loads each visit's machine and store <br> 3. Sorts the visits by the same priority as `GetMachineStatuses()`, then by `scheduledDate`. This is the table of priority repairs on the repair schedule dashboard. |
| **Returns** | A list of visits (id, scheduledDate, assignedToUserId and username, completedAt, notes), each with its machine (id, machineType, status, `canFillOrders`, serviceDueBy, `isOverdue`) and store (id, name, address) |
| **Errors** | Store not found; user not found or not repair staff; invalid date range; caller not permitted |

###### ScheduleMaintenance

```js
ScheduleMaintenance(MachineID : int, ScheduledDate : date, AssignedToUserID? : int, VisitID? : int, Notes? : string)
```

| | |
| :---- | :---- |
| **Service** | Schedule service |
| **Parameters** | `MachineID`: the machine to service <br> `ScheduledDate`: the date of the visit <br> `AssignedToUserID`: the repair staff member doing the visit; defaults to the caller <br> `VisitID`: an open visit to reschedule or reassign; when left out, a new visit is created <br> `Notes`: notes for the visit, at most 1,000 characters |
| **Permissions** | Repair staff for the machine's store; a super_admin |
| **Behavior** | 1. Searches for the machine (and the visit, if `VisitID` is given) in the caller's scoped tables. The visit must belong to the machine and must not be completed. <br> 2. Checks that `ScheduledDate` is not in the past and is not after the machine's `serviceDueBy`, so a visit can never be scheduled past a deadline <br> 3. Checks that `AssignedToUserID` is repair staff for the machine's store <br> 4. Inside `transaction.atomic()`, creates or updates the MaintenanceSchedule row and adds a SyncOutbox row <br> 5. If the visit was assigned to someone else, sends them a Notification with the machine, store, and date |
| **Returns** | The visit (same format as `GetMaintenanceSchedule()`) |
| **Errors** | Machine or visit not found; visit already completed; date in the past or after `serviceDueBy`; assigned user is not repair staff for the store; notes too long; caller not permitted |

###### ImportMaintenanceCSV

```js
ImportMaintenanceCSV(File : file)
```

| | |
| :---- | :---- |
| **Service** | Schedule service |
| **Parameters** | `File`: a CSV file of machine maintenance records, at most 10,000 rows and 5 MB. The first line must be the header `store_address,machine_type,operational_date,status_date,status`. |
| **Permissions** | Repair staff, for rows at their stores; a super_admin |
| **Behavior** | 1. Creates a CSVImport row with `importType` set to maintenance records, `status` set to `validating`, and `uploadedByUserId` set to the caller <br> 2. **Validation pass** (nothing is written). Each row is checked with the same serializer the API uses, and every problem is recorded as (line number, field, message): <br> &nbsp;&nbsp;• `store_address` matches an active Store's `address` that is in the caller's scope <br> &nbsp;&nbsp;• `machine_type` is a known machine type code <br> &nbsp;&nbsp;• `operational_date` is a valid date (`YYYY-MM-DD`) and not in the future <br> &nbsp;&nbsp;• `status_date` is a valid date and time, not in the future, and not before `operational_date` <br> &nbsp;&nbsp;• `status` is one of the seven statuses <br> &nbsp;&nbsp;• for each machine, the rows in `status_date` order never have a `repair-end` without a `repair-start` before it <br> 3. If any row has an error, sets the import to `failed`, saves the errors on it, and stops. Nothing else is saved. <br> 4. **Write pass.** Each row's machine is found by (store, `machine_type`, `operational_date`). A machine that does not exist yet is created with `operationalSince` set from `operational_date`. Rows that are already in the machine's MachineStatusLog (same status and time) are skipped, so the same file can be uploaded twice safely. For each machine, inside `transaction.atomic()` and using `bulk_create`: <br> &nbsp;&nbsp;• adds a MachineStatusLog row for each row, with `source` set to `CSV import` and `csvImportId` set <br> &nbsp;&nbsp;• if the newest row is newer than the machine's `statusRecordedAt`, sets the machine's status from it and applies the status rules. Older rows only add history. <br> &nbsp;&nbsp;• adds a SyncOutbox row for the changes <br> Rows for the caller's own store node are written directly. Rows for other stores are sent to each store's node, which writes them in its own transaction; a store that is offline applies them when it reconnects. <br> 5. Sets the import to `succeeded` |
| **Returns** | The CSVImport (id, status, createdAt) with the number of rows read, written, and skipped as duplicates, the number of machines created and updated, and, if it failed, the list of errors (line number, field, message) |
| **Errors** | No file; not a CSV file; file too large or too many rows; header missing or wrong; validation errors (returned in the import's errors, not as a request error); caller not permitted |

###### PlanRepairRoute

```js
PlanRepairRoute(Date : date, StartLatitude? : float, StartLongitude? : float, VisitIDs? : int[], Save : bool = false)
```

| | |
| :---- | :---- |
| **Service** | Schedule service |
| **Parameters** | `Date`: the workday to plan <br> `StartLatitude`, `StartLongitude`: where the repair staff member starts the day; when left out, the route starts at the first stop. This location is used only to plan the route and is not stored. <br> `VisitIDs`: the visits to plan; when left out, the caller's open visits that are overdue or scheduled on or before `Date` are used, plus visits due within the next 7 days if there is time left in the day <br> `Save`: when true, sets the `scheduledDate` of every visit in the route to `Date` |
| **Permissions** | Repair staff, for their own visits |
| **Behavior** | 1. Loads the visits and each visit's machine and store. Visits must be assigned to the caller and not completed. <br> 2. Groups the visits by store, so each store is one stop. A stop is **required** if any of its machines is shut down, `out-of-order`, overdue, or due on or before `Date`. Other stops are optional. <br> 3. Estimates the travel time between each pair of stops from the stores' `latitude` and `longitude`: the straight-line (haversine) distance × 1.3 for roads, at 45 mph. The time at each stop is 45 minutes per machine. These are starting values to be tuned, and can be replaced with a maps API later without changing this function. <br> 4. Orders the required stops by nearest neighbor from the start location, then improves the order with 2-opt (swapping pairs of stops while that shortens the total travel time) <br> 5. Adds optional stops one at a time, highest priority first, at the point in the route where they add the least travel time, while the day stays within 8 hours. Required stops are always kept, even if they go over 8 hours; the route then includes a warning. <br> 6. If `Save` is true, inside `transaction.atomic()` updates each visit's `scheduledDate` to `Date` and adds a SyncOutbox row. A visit is never moved past its machine's `serviceDueBy`. |
| **Returns** | The ordered stops, each with the store (id, name, address, latitude, longitude), its visits and machines, the estimated arrival time, the travel time from the previous stop, and whether it is required; the total travel and working time; the visits that did not fit; and a warning if the required stops take more than 8 hours |
| **Errors** | Invalid date; start location invalid (only one of latitude or longitude given, or out of range); visit not found, completed, or not assigned to the caller; store has no location; no visits to plan; caller not permitted |

##### Notification service

###### SendMaintenanceAlerts

```js
SendMaintenanceAlerts()
```

| | |
| :---- | :---- |
| **Service** | Notification service |
| **Parameters** | None |
| **Permissions** | Run by each store node once an hour for its own machines. Not exposed to the app. |
| **Behavior** | 1. Loads the store's machines that are in warning, overdue, or with `serviceDueBy` within the next 7 days <br> 2. Creates an alert for each of the following, for the machine's assigned visit owner (or every repair staff member for the store if it has no visit): <br> &nbsp;&nbsp;• **warning time running out:** the machine is in `warning` with less than a quarter of `maxWarningDuration` left <br> &nbsp;&nbsp;• **upcoming:** `serviceDueBy` is within the next 7 days, including `error` and `schedule-service` deadlines <br> &nbsp;&nbsp;• **overdue:** `serviceDueBy` has passed. Overdue alerts also go to the store's managers. <br> 3. Skips an alert if the same user already has an unread Notification of the same kind for the same machine from the last 24 hours, so repeating the job does not flood the dashboard <br> 4. Creates the Notifications (type machine warning, with `storeId` and `machineId`) |
| **Returns** | The number of Notifications sent, by kind |
| **Errors** | None. A machine whose store has no repair staff is logged as a warning so a super_admin can assign someone. |

#### Supply Forecasting Module

The Supply Forecasting Module is split into the two components described in the High-Level Design: the Import service and the Forecast service. It forecasts how much of each supply item every store will use each day for the upcoming month, so logistics managers can plan supply schedules. Supply items are Ingredient rows, which include physical supplies such as cups and lids as well as drink ingredients. As in the other modules, the caller's identity, role, and scope come from their login token. "Logistics manager for the store's region" means the store's `regionId` is the logistics manager's `regionId`.

Forecasts, supply schedules, and supply usage imports are regional data. They are stored on the region's supply hub node and shared with the stores in that region, so `CheckInventory()` and `CheckForecastedShortages()` can read a store's forecast from its own node, even while the hub is offline. Each forecast run adds new SupplyForecast rows instead of overwriting old ones. Every reader uses the most recent run for each store and ingredient.

Forecasts use a seasonal time-series model, never a large language model. Prophet is used by default, with weekly and yearly seasonality. SARIMA (`statsmodels`, with a weekly period) is used for any series Prophet cannot fit. Fitting runs in a background worker (e.g., Celery), never inside an app request.

![Supply Forecasting Module](misc/BackendUML/SupplyForecastingModule.png)

##### Import service

###### ImportSupplyUsageCSV

```js
ImportSupplyUsageCSV(File : file)
```

| | |
| :---- | :---- |
| **Service** | Import service |
| **Parameters** | `File`: a CSV file of supply usage history, at most 10,000 rows and 5 MB. The first line must be the header `store_address,supply_item,date,quantity_used`. |
| **Permissions** | A logistics_manager, for rows at stores in their region; a super_admin |
| **Behavior** | 1. Creates a CSVImport row with `importType` set to supply usage, `status` set to `validating`, and `uploadedByUserId` set to the caller <br> 2. **Validation pass** (nothing is written). Each row is checked with the same serializer the API uses, and every problem is recorded as (line number, field, message): <br> &nbsp;&nbsp;• `store_address` matches an active Store's `address` in the caller's region <br> &nbsp;&nbsp;• `supply_item` matches an active Ingredient's name (ignoring case) <br> &nbsp;&nbsp;• `date` is a valid date (`YYYY-MM-DD`) and not in the future <br> &nbsp;&nbsp;• `quantity_used` is a number that is 0 or more, in the ingredient's unit <br> &nbsp;&nbsp;• the same (store, supply item, date) does not appear twice in the file <br> 3. If any row has an error, sets the import to `failed`, saves the errors on it, and stops. Nothing else is saved. <br> 4. **Write pass.** Inside `transaction.atomic()`, saves the validated rows with the import using `bulk_create`, and adds a SyncOutbox row. How these rows are stored is left to the database design; this module only needs to read every imported (store, ingredient, date, quantity used) row by store and ingredient. If a later import contains the same (store, supply item, date), the newer import's value is used. <br> 5. Sets the import to `succeeded` <br> 6. Queues `RunSupplyForecast()` for each store and ingredient in the file, with `ImportID` set to this import |
| **Returns** | The CSVImport (id, status, createdAt) with the number of rows read and written, the stores and supply items it covers, the date range it covers, and, if it failed, the list of errors (line number, field, message) |
| **Errors** | No file; not a CSV file; file too large or too many rows; header missing or wrong; validation errors (returned in the import's errors, not as a request error); caller not permitted |

##### Forecast service

###### RunSupplyForecast

```js
RunSupplyForecast(StoreIDs? : int[], IngredientIDs? : int[], ImportID? : int)
```

| | |
| :---- | :---- |
| **Service** | Forecast service |
| **Parameters** | `StoreIDs`: the stores to forecast; when left out, every store in the region is forecast <br> `IngredientIDs`: the supply items to forecast; when left out, every item the store has an Inventory row for is forecast <br> `ImportID`: the import that triggered this run, saved on the forecast rows |
| **Permissions** | Run by the supply hub node every night for its region, and after each import. A logistics_manager for the stores' region, or a super_admin, can also start it from the supply dashboard. |
| **Behavior** | 1. For each store and ingredient, builds a daily usage history: <br> &nbsp;&nbsp;• the imported rows from `ImportSupplyUsageCSV()` <br> &nbsp;&nbsp;• the store's InventoryUsage rows with reason `order` or `waste`, added up for each day. These are requested from the store's node, or from a peer holding its backup copy if that node is offline. <br> For a day that appears in both, the InventoryUsage total is used, since it is recorded by the store itself. <br> 2. Skips any series with less than 60 days of history, and reports it as not enough history. Yearly seasonality is only turned on for series with at least a year of history. These are starting values to be tuned. <br> 3. Fits the model to each series and predicts each of the next 30 days, with an 80% uncertainty interval. Since usage cannot be negative, any prediction, `lowerBound`, or `upperBound` below 0 is set to 0. Clipping all three the same way keeps `lowerBound <= predictedQuantity <= upperBound`. <br> 4. Checks each model's accuracy by also fitting it without the last 30 days of history and comparing its predictions with what was actually used (mean absolute percentage error). Models that do much worse than simply repeating last month's usage are logged, so the settings can be tuned. <br> 5. Inside `transaction.atomic()`, saves a SupplyForecast row for each store, ingredient, and day (`predictedQuantity`, `lowerBound`, `upperBound`, `modelType`, `csvImportId`, `createdAt`) using `bulk_create`, and adds a SyncOutbox row so the forecast reaches the stores in the region |
| **Returns** | The number of series forecast, the series skipped for not having enough history (storeId, ingredientId, days of history), and each model's accuracy |
| **Errors** | Store, ingredient, or import not found; caller not permitted. A series that cannot be forecast is reported in the result instead of failing the whole run. |

###### GetSupplyForecast

```js
GetSupplyForecast(StoreID? : int, IngredientIDs? : int[], StartDate? : date, EndDate? : date, GroupBy : string = "day")
```

| | |
| :---- | :---- |
| **Service** | Forecast service |
| **Parameters** | `StoreID`: the store to show; when left out, every store the caller can see is included <br> `IngredientIDs`: limits the result to these supply items <br> `StartDate`, `EndDate`: the days to show, within the next 30 days; defaults to all of them <br> `GroupBy`: `day` (default) or `week` |
| **Permissions** | A logistics_manager for the store's region; a manager or admin for the store; a super_admin. Leaving out `StoreID` covers the caller's region (logistics_manager), the caller's store (manager, admin), or every store (super_admin). |
| **Behavior** | 1. Loads the most recent SupplyForecast run for each store and ingredient, for the days requested <br> 2. Adds the predictions up by `GroupBy` <br> 3. Calls `CheckInventory()` for each store to get the current `quantity` and `predictedRunOutDate` <br> 4. Loads each store and ingredient's SupplySchedule, if any, and works out how much it will deliver in the forecast period <br> 5. Works out the **expected shortfall**: forecast usage (using `upperBound`, so the estimate is on the safe side) minus the current quantity and scheduled deliveries. A shortfall above 0 means the store is expected to run out. <br> 6. Works out a **suggested quantity** for each delivery frequency: the forecast usage, using `upperBound`, over one period of that frequency. This is the value the logistics manager starts from when creating or updating a supply schedule. |
| **Returns** | For each store and ingredient: the predictions for each period (date, predictedQuantity, lowerBound, upperBound), the total predicted for the whole range, the current quantity, predictedRunOutDate, the supply schedule (if any), the expected shortfall, the suggested quantity for each frequency, and when the forecast was made (`createdAt`). An item with no forecast is returned with a note saying why (e.g., not enough history). |
| **Errors** | Store not found; ingredient not found; dates outside the next 30 days; invalid grouping; caller not permitted |

###### SaveSupplySchedule

```js
SaveSupplySchedule(StoreID : int, IngredientID : int, SupplyHubID : int, Quantity : float, Frequency : string, StartDate? : date, ScheduleID? : int)
```

| | |
| :---- | :---- |
| **Service** | Forecast service |
| **Parameters** | `StoreID`: the store being supplied <br> `IngredientID`: the supply item <br> `SupplyHubID`: the hub that supplies it <br> `Quantity`: the amount delivered each time, in the ingredient's unit; more than 0 <br> `Frequency`: `daily`, `weekly`, `biweekly`, or `monthly` <br> `StartDate`: the date of the first delivery, in the store's local date. Later deliveries are one `Frequency` apart from it. When creating a schedule, defaults to today at the store; when updating, the schedule keeps its current `startDate` unless a new one is given. A new `StartDate` cannot be in the past. <br> `ScheduleID`: the schedule to update; when left out, a new schedule is created |
| **Permissions** | A logistics_manager for the store's region; a super_admin |
| **Behavior** | 1. Checks that the store, ingredient, and hub exist and are active, and that the schedule (if `ScheduleID` is given) is for this store and ingredient <br> 2. Checks that the hub is within 1,000 miles of the store, using the haversine distance between their `latitude` and `longitude`. A hub in another region may be used, as long as it is within the limit. <br> 3. Checks that the store has no other schedule for this ingredient, so each store and ingredient has at most one schedule <br> 4. Checks that `StartDate`, if given, is today or later in the store's time zone <br> 5. Inside `transaction.atomic()`, creates or updates the SupplySchedule row with its `startDate` and with `createdByUserId` set to the caller, and adds a SyncOutbox row <br> 6. Writes an AuditLog entry with the before and after values <br> 7. If `Quantity` is less than the suggested quantity from `GetSupplyForecast()` for this frequency, the schedule is still saved, and the result includes a warning |
| **Returns** | The SupplySchedule (id, supplyHubId, storeId, ingredientId, quantity, frequency, startDate, createdByUserId), the hub's distance from the store, and a warning if the quantity is below the forecast |
| **Errors** | Store, ingredient, hub, or schedule not found; hub more than 1,000 miles from the store; store already has a schedule for this ingredient; quantity is 0 or less; invalid frequency; start date in the past; caller not permitted |

###### GetSupplySchedules

```js
GetSupplySchedules(StoreID? : int, SupplyHubID? : int, IngredientIDs? : int[])
```

| | |
| :---- | :---- |
| **Service** | Forecast service |
| **Parameters** | `StoreID`: limits the result to one store <br> `SupplyHubID`: limits the result to one hub <br> `IngredientIDs`: limits the result to these supply items |
| **Permissions** | A logistics_manager for the stores' region; a manager or admin for the store; a super_admin. When no store is given, the result covers the caller's region, store, or every store. |
| **Behavior** | 1. Searches the caller's scoped SupplySchedule table, filtered by the parameters given <br> 2. Loads each schedule's store, hub, and ingredient <br> 3. Sorts the schedules by store, then by ingredient |
| **Returns** | A list of schedules (id, store id and name, hub id and name, ingredient id, name, and unit, quantity, frequency, startDate, createdByUserId) |
| **Errors** | Store, hub, or ingredient not found; caller not permitted |

###### DeleteSupplySchedule

```js
DeleteSupplySchedule(ScheduleID : int)
```

| | |
| :---- | :---- |
| **Service** | Forecast service |
| **Parameters** | `ScheduleID`: the schedule to remove |
| **Permissions** | A logistics_manager for the store's region; a super_admin |
| **Behavior** | 1. Searches for the schedule in the caller's scoped SupplySchedule table <br> 2. Inside `transaction.atomic()`, deletes the SupplySchedule row and adds a SyncOutbox row. Shipments already created from the schedule are not changed. <br> 3. Writes an AuditLog entry with the deleted values |
| **Returns** | True if the schedule was deleted, or an error |
| **Errors** | Schedule not found; caller not permitted |

## System performance
CodePop has no central server or any central database, so there's no place that gets overloaded.
Every store runs on its own node and handles its own orders. Adding a store also adds a server so the system grows sideways instead of piling more work on one machine. This is how we support hundreds of stores across all of our regions without a central database.

### Where the load comes from

| Load | Why | Goal |
| :---- | :---- | :---- |
| Rush hours (lunch, after school) | Lots of orders hit one store at once | Ordering stays fast |
| Store-to-store sync | More stores in a region means more changes to send | Changes reach the region within 5 seconds |
| CSV imports (supply usage and maintenance) | Files can have up to 10,000 rows | Validated and saved within 2 seconds |
| Repair route planning | Lots of possible routes to compare | Within 3 seconds for up to 50 stops |
| Supply forecasting  | Slow to fit on a long usage history | Can't slow down ordering |
| AI chatbot (DialoGPT) | Language models are slow | Replies in under 2 seconds |
| Outside services (Stripe, MapBox) | We don't control how fast they respond | Can't freeze the app & crash |

### How we handle it

* Each store only handles its own customers, so a rush at one store doesn't affect any of our other stores.
* Placing an order only does the quick steps like: check the cart, start the Stripe payment, and save the order in one database transaction `(transaction.atomic())`. Everything else, like notification, and total revnue is handed to the Celery worker to do in the background.
* The menu, ingredients, and user preferences are cached in Redis on each node, since they're read much more often than they change. When that data changes, its cache entry is cleared.

### Database

* Django already adds indexes on primary and foreign keys. We add extra indexes on the fields we search by the most:
    * Order: (`storeId`, `status`) and (`storeId`, `createdAt`)
    * `InventoryUsage`:(`inventoryId`, `createdAt`), for forecasting and inventory totals
    * `Machine`: (`storeId`, `status`) and `serviceDueBy`, for the repair dashboard
    * `SyncOutbox`: `sentAt`, so the worker can quickly find changes that haven't been sent yet
    * `User.emailHash`: unique index, for looking up users at login

* Use `select_related` and `prefetch_related` so loading an order with all its drinks only takes about a couple queries instead of one per drink
* Dashboards load data a page at a time and by the date range instead of all at once.
* `Inventory.quantity` is kept as a running total that's updated every time stock changes

### Store-to-store sync

* Everytime synced data changes, a row is added to `SyncOutbox` in the same transaction. Every second or two, the Celery worker
sends the new rows in a batch to the other stores in the region. This keeps the sync under 5 seconds.
* only the changes are sent, never the whole tabels.
* Changes going to other regions are passed along by a few relay nodes (the regional supply hubs), so a store never has to talk to every store in the country. This can take longer than 5 seconds, which is alright for stuff like profile edits.
* Stores never have to lock each other's data. Every row has an ID no other store can create, and every change has a version number.
* Each store's own data is also backed up to at least two other stores in its region. This happens in the background so it won't slow down orders.

### Offline stores

* If a store loses internet, it keeps taking orders on its own node and keeps saving changes to `SyncOutbox`.
* Card payments made while offline aren't taken but in line, and the drink won't start until the payment goes through.
* When the store reconnects to the internet, the worker sends the saved up changes in batches, oldest first, so it doesn't flood the other stores.

### Heavy jobs

* CSV imports, forecasting, and route planning run in the Celery worker, not while the user waits on a page, so a big upload never slows down the ordering.
* Forecasts run on a schedule (maybe overnight) and are saved to `SupplyForecast`. Dashboards just read the saved results.

### AI chatbot

* The DialoGPT model is loaded into memory once when the worker starts, not every time someone sends a message.
* Each message only sends the current conversation to the model, not the user's whole history.
* If a reply takes more than 2 seconds, the chat shows a "still working on it" message instead of freezing.

### Outside services

* Every call to Stripe, MapBox, and FCM has a time limit, so a slow service can't freeze the app.
* Stripe tells us when a payment finishes (using webhooks), so we don't have to keep asking.
* Push notifications are sent by the Celery worker, so a slow notification never delays an order.

## Security risks

Security is built on Django's login and permission system. Because there's no central server, we also need stores to prove to each other that the data they send is really theirs. Every request checks both the user's role and their scope (one store, one region, or the whole country), all traffic is encrypted, and card numbers never touch our servers since we are using Stripe.

### Authentication and authorization
#### Logging in

* Every store has a copy of every account (including the password hash), so any store can check a login on its own, even if other stores are offline.
* Users can log in with their email or username. Since emails are stored encrypted, we look them up using `User.emailHash`, a keyed hash of the email.
* After logging in, the user gets a login token. Every store trusts the same signing keys, so a token from one store works at any other store. These signing keys are replaced on a sechdule.
    * Tokens expire quickly (lets say after 15 minutes) and are renewed with a longer lasting refresh token.
    * When an admin freezes an account, the change is sent to every store right away instead of waiting for the next sync. A frozen account can't renew its token.
* Passwords must pass Django's password checks (is it long enough, too common, not just all numbers, not too close to the acutal username). Managers, admins, logistics managers, and super admins need longer passwords with special characters.
* The login page limits how many tries someone gets, to slow down password guessing.

#### Roles and scope

* Each role is a Django group: `account_user`, `manager`, `admin`, `logistics_manager`, `repair_staff`, `super_admin`. A `general_user` does not have an account and can only order as a guest.
* A user's scope comes from `StaffAssignment`(which stores a manager, admin, or repair staff member covers) and `User.regionId` (which region a logistics manager covers).
* We check in layers, so one missed check doesn't leak data:
    * Every endpoint checks the user's role.
    * Database queries go through a filter that only returns rows from the user's own stores or region.
    * All views are built on one shared base view that always applies that filter, so no single view can skip it.
* The server decides what a user can see based on their login token, never on anything the app sends.

| Role | Scope | Can do | Cannot do |
|---|---|---|---|
| general_user | None (no account) | Browse the menu, order and pay as a guest | Save preferences, earn points |
| account_user | Own account, at any store | Orders, favorites, preferences, points, ratings | See anyone else's data |
| manager | One store | Revenue, inventory and machine status for their own store, supply requests for it | See other stores, create accounts |
| logistics_manager | One region | Manage supply requests and deliveries between hubs and stores | See user accounts or revenue |
| repair_staff | Assigned stores | Update machine status, see the maintenance schedule | See revenue or user data |
| admin | One store | Update, remove, or unlock user accounts for their store, create manager accounts, appeal to a super_admin | See other stores, change the store list or store keys |
| super_admin | Whole country | Everything above, plus register stores and hubs and revoke store keys | n/a |

#### Trust between stores

* When a store is registered, it creates its own key pair.
    * The private key stays on that store's machine in a file only CodePop can read.
    * The public key is saved in `Store.publicKey` and copied to every store.
* Every batch a store sends is signed with its private key. The store that gets it checks that:
    * The signature matches the sender's public key.
    * The sender's key hasn't been revoked.
    * The timestamps aren't too far in the future compared to its own clock
    * The sender is allowed to change that data(like only a store can change its own orders and machines)
* If any check fails, the batch is thrown out and logged.
* When a super admin revokes a store's key, it's sent to every store right away and saved.

### Data encryption

* In transit: all traffic uses HTTPS, between the app and a store between stores.
* Passwords: hashed with Django. Each hash is salted and slow to crack, so a stolen hash is hard to use.
* Email and other personal info: encrypted in the database, so the app can still read it when needed.
* Location: live location is kept in Redis only while an order is active and expires on its own. Any location we do save is encrypted and deleted after a set time(24hrs after pickup).

### Compliance

* Payments: Stripe handles all card data. Card details are typed into Stripe's own form, so they are not saved on our servers. We only save Stripe's payment ID and the status. This leaves most of the card security to Stripe.
* Privacy laws: we follow the main ideas behind laws like GDPR and CCPA. Users opt in to features that use their data, they can see what we have about them, and deleting their account removes it from every store.

### Sensitive data

| Data | Where it's stored | How it's protected |
| :---- | :---- | :---- |
| Passwords | Every store | Hashed |
| Email | Every store | Encrypted, `emailHash` for lookup |
| Preferences, favorites, ratings | Every store | HTTPS, only the owner can see them |
| Payment info | Stripe only | We only keep Stripe's payment ID and status |
| Location | The store's Redis, for a short time | Expires, encrypted if saved, never synced |
| Revenue and expenses | The store, plus two backup stores | Only that store's manager and admin, and super admins |
| Inventory and supply data | The store and its supply hub | Role and scope checks |
| Maintenance logs | The store, plus two backup stores | Only assigned repair staff, entries can't be edited |
| Store private keys | That one store only | Protected file, never synced |

### Privacy

* Users opt in to every feature that uses their personal data: location, drink preferences, and email.
* Location is only used while an order is active, it's never shared with other stores, and is deleted after pickup
* Stores only share what other stores need to serve the user(account, preferences, favorites, points). Payment info and location are never shared.
* Deleting an account syncs like any other change, so every store deletes its copy.

### Risks and mitigations

These are the risks from the High-Level Design, with how we'll build each fix

| Risk | Mitigation |
| :---- | :---- |
| **User Geolocation:** Geolocation shows how close a user is to the store. If it leaks, someone else could track the user. | Location is sent over HTTPS, it's only used to work out distance, and not stored after. Users can turn it off and pick a pickup time instead |
| **User Input (AI):** Bad input could make the AI reveal information it should not have. | Users do not type directly into the recommendation AI. Where they do type (preferences, complaints), the input is checked and cleaned before it reaches the model. |
| **Payment Information:** Handling payments means a breach could cause financial harm. | Stripe handles all our card details, so our server never stores them. |
| **Allergies:** A customer with an allergy could get sick or be seriously harmed by one of our drinks. | Every drink lists its allergens clearly before the user buys it. |
| **User Information:** An account could be taken over and used to buy drinks or read personal data. | Passwords are hashed, sensitive fields are encrypted, and a user can contact an admin to freeze an account or reset a password. |
| **Store Revenue Information:** A manager account could be hacked and revenue data could be stolen. | Managers and admins must use longer passwords, with special characters. Managers only see their own store's data. |
| **Legal Issues:** A customer could try to hold the company responsible, for example, if an AI made a drink that has something they are allergic to. | Guests see a warning when they order an AI made drink. Account users agree to terms when they sign up. |
| **Hacked Store:** Someone takes over one store's machine or steals its signing key. Because every store holds a copy of every account, they would also get every user's email and password hash. | Hashes are salted and slow to guess, so a stolen hash is hard to use. A stolen key only lets the attacker act as that one store, and a super_admin can revoke it. Every request between stores is logged. **Tradeoff:** We copy accounts to every store so that any store can log a user in without asking another. That makes one hacked store cost more. We accept this because keeping each account at one store locks users out when that store is down. |
| **Fake Timestamps:** The newest change wins, so someone with a stolen store key could mark a change with a future time and it would beat real data. | Every change is signed. A store ignores changes with a time too far ahead of its own clock, and ignores anything signed by a revoked key. |
| **Conflicting Data:** Two stores can change the same thing before they sync, and one change gets lost. Points are the worst case, because a user could spend the same points at two stores. | Points are saved as a list of earn and spend entries instead of one number. Stores only add entries, and the lists are combined when they sync, so nothing gets overwritten. |
| **Slow Updates:** A change only reaches other stores at the next sync. If an admin freezes a hacked account, other stores keep accepting it until then. | Freezing an account and revoking a store key are sent right away instead of waiting for the next sync. |
| **Role or Scope Bypass:** A manager sees another store's revenue, or a repair worker sees user data. | The server checks the role and the scope on every request using the user's token, not anything the app sends. We test every role against what they should be able to do. |
| **Fake Supply Requests or Machine Records:** Someone creates a fake supply request, or changes a machine's status to hide an overdue repair. An error must be fixed within a week and schedule service within a month, so a changed status can hide a missed deadline | Only logistics_manager and manager can make supply requests, and only for their own scope. Only repair_staff and the machine can change a machine's status. Every change is logged with who made it and when. |

## Programming languages, libraries, frameworks, and third-party systems

### Front-End

* Framework: React native (Supposedly supports apps on both IOS and Android, provides web functionality)
* Languages: JavaScript, HTML, CSS (web dev languages)

### Middle-End

* Framework: Django (implements middleware pattern)
* Languages: Python (Django is for Python)

### Back-End

* Framework: Django (creation of website, sending email) 
* Database: PostgreSQL 
* Languages:Python (used in Django), SQL(interfaces with databases)

### APIs & External Services

* Payment system: Stripe API

1. Set up stripe account and API keys
2. Integrate Stripe’s Mobile SDK for the frontend (checkout screen)
3. Create payment intents on backend
4. Handle payment confirmation on the frontend
5(4b). Pass the client_secret to frontend
6(4c). the Stripe SDK to confirm the payment by calling confirmPayment
7(4d). Set Up Webhooks for Payment Status Tracking (notifies backend if payment was successful, failed, etc.)

* Geolocation: MapBox

1. Create mapBox account and obtain access token
2. Integrate MapBox SDK into frontend
3. Use the Geolocation API or Mapbox’s GeolocateControl to get the user’s current coordinates.
4. Set up proximity alerts


* Random drink generation: Pandas 

1. Use a pandas DataFrame to prep data
2. Convert features into numerical values
3. Define a similarity metric for the drinks (probably cosine_similarity)
4. Build recommendation function
5. Integrate model into backend

(I, Peter Thornley, have never used Pandas or a DataFrame.)
(I did some cursory research, and this should work, but I'm no authority.)



* Complaints chatbot: DialoGPT (Hugging Face)
1. Set up an environment and load DialoGPT model
2. Create a function to generate responses
3. Set up an API endpoint (so that the app’s frontend can call it)
4. Integrate into frontend



* Loading screens: Gemini AI Images

1. Preload a few images we like
2. Embed the preloaded images into the app
(While I have verified that all of these will work as written, they are mostly borrowed from the old LLD doc.)
(Our plans for the services, languages, apis and such have not changed, and as such I found the old version to mostly be accurate.)
(This scares me. -Peter.)

## Deployment plan

### 1. Development Environment Setup

- TODO

### 2. Staging Environment

- TODO

### 3. User Acceptance Testing (UAT)

- TODO

### 4. Production Environment Setup

- TODO

### 5. Production Deployment

- TODO

### 6. Post-Deployment Monitoring & Maintenance

- TODO

### 7. Scaling & Future Enhancements

- TODO
