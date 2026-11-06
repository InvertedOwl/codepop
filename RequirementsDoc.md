# CodePop Requirements Document

## Introduction

### Overview of CodePop

CodePop is an innovative beverage application that leverages advanced technology, including AI and automation, to redefine the customer experience in soda customization and ordering. Designed to function seamlessly across multiple platforms, including handheld devices and desktops, CodePop aims to provide users with a unique and efficient way to create, customize, and order their favorite drinks. The application is geared towards minimal human intervention, utilizing AI and automated systems to manage inventory, process orders, and provide customer support.

### Purpose of Requirements Document

The purpose of this requirements document is to provide a comprehensive outline for the functionality of the CodePop software. This document serves to keep developers and stakeholders on the same page in regards to basic requirements of CodePop going forward. 

### Introduction to MoSCoW Analysis

To effectively prioritize the requirements for this application, we will use MoSCoW analysis. This method categorizes requirements into four groups:

- **Must Have *(M)*:** Essential features needed for the application to function correctly.
- **Should Have *(S)*:** Important but not critical features that enhance user experience.
- **Could Have *(C)*:** Desirable features that are not essential but could add value to the application.
- **Won’t Have *(W)*:** Features that are not relevant or feasible at this stage.

In this document, these categories will be indicated with the following abbreviations added to each requirement for clarity:
- **M** for Must Have
- **S** for Should Have
- **C** for Could Have
- **W** for Won’t Have

These abbreviations will facilitate a clear and efficient understanding of the priority and scope of each requirement.

## Requirements

### Functional Requirements

**Device Accessibility:**
*(M)* Prioritize functionality for handheld devices, specifically mobile devices. CodePop must be deployed and run on iOS and Android without crashing. Similarly, CodePop must also function as a website and maintain at least a 99% uptime. The site will retain functionality on the most up to date versions of Google Chrome (and Chromium-based browsers such as Microsoft Edge), Safari, and Mozilla Firefox.

**Ability to Sign Up and Sign In:**
*(M)* A variety of users can sign into the app/website, including Users without an account, Users with an account, Managers, Repair Staff, and Admins.
- Users can use CodePop without an account, but their information (favorites and preferences) will not get saved.
- Users with an account can save preferences and favorites, and order from any store. 
  - *(C)* They can also select a preferred location that will be the default location for their order when they select a location before payment.
- Managers can see inventory, complaints, and revenue/payments for their store. They can also issue refunds.
- Logistic managers can access store data, such as current stocks of items, for all stores in their region. They also have access to data from the supply hub(s) they manage.
- Repair staff can manage schedules for machines they are in charge of at store locations they manage.
- Admins can have access to user data and accounts (ex. remove problematic accounts or add a manager account) for their store.
- Super Admins can access the all of the data an admin can access, but for any store.

**New User Tutorial:**
*(S)* New users signing up will be given a brief tutorial to get them familiar with the CodePop interface and how to use it after creating an account. This tutorial will be shown to all new users, and can be accessed later if the user forgets how to use the interface.
- *(C)* If the interface changes significantly, then all users (excluding any who opt-out) should be shown a tutorial again in order to understand the new layout.
- *(C)* The user should be able to disable all future interface tutorials if they find the tutorials annoying.

**Ordering and AI Integration:**
There are three different ways to order sodas on CodePop:

- **Manual Creation and Customization:**
  *(M)* The user will be given a layered interface to choose their soda flavor, how much ice they want (ex. light, medium, heavy), syrup flavor and how many pumps they want in their drink, and the flavor of cream and how much (ex. light, medium, heavy). Items can be excluded, such as if the user does not want any cream in their soda.

- **AI Randomized Soda:** 
  *(M)* An AI will create a soda for the user using a random combination of soda flavor, ice amount, syrup flavor and pumps, and cream. The user can review the drink and re-randomize, and the AI will create a new drink. Users must be able to add their preferences to prevent the AI from suggesting certain soda flavors, syrup flavors, or add-ins or to make it more likely the AI will recommend certain soda flavors, syrup flavors, or add-ins. To enable this, a page or dashboard must be a part of the app to select the user's preferences. Users without an account will not get this option, but they will get text in place of the “personalized-randomize” button that says they can get more personalized creations via account creation. General Users can get randomized drinks based on popular flavors as a placeholder.

  - *(C)* The user should be able to define their own preset drinks, either ones created manually or by the AI. These user-defined preset drinks can be added to a tab or menu so that they can select order one of their presets at a later date.

- **Preset Menu and Seasonal Drinks:** 
  *(C)* If the user wants to order a non-randomized, preset drink, there will be a menu with a variety of drinks the user can pick from. This menu will also include a seasonal section, with different sodas swapping out throughout the year (flavors of in-season fruits and drinks for special events).

- *(M)* For all options, the user can order multiple sodas, remove, review, and edit sodas in the cart, or cancel before they make a payment.

**Payment:** 
*(M)* The user will pay for their soda(s) as soon as they submit their order either on the app or the website. If the cart is empty, no transactions will take place. If the user cancels an order before its drinks have started being made, they must be refunded immediately. Once a drink has been made, the order cannot be canceled or refunded; if a drink is wrong, the user can request a remake through the Customer Support Chatbot. To prevent theft, the user is given an order code after payment that they can input into their cooler at the location.  *(C)* There will also be an option to save credit/debit card or payment methods for future use. If the previous payment method is saved, a way to select it instead of entering payment details each time should be presented to the user.

**Geolocation and AI:**
*(S)* Before submitting and paying for an order, the app will ask for the user’s location. Different options will be available depending on whether the user accepts to share their location:
  - **Accept:** The user will be shown a list of nearby CodePop store locations based on their location and pickup time. They should then select a store from which to pick up their order. This must be done before payment to ensure that the order is sent to a location where the user can pick it up. If the user is enroute, an AI will track how fast the user is approaching and how much time the order will take to assemble if they consent to using this feature.
    - Using both of these data points, the AI will determine how close the user needs to be to the CodePop location before the robots begin making the order. If the user location is for some reason unavailable, the user will be notified and the process described in the Deny section will be followed. If the user does not want to start drink preparation based on distance, they will also be shown the "start" button as described in the Deny section.

  - **Deny:** The user will be shown a list of all locations. They must choose one location to pick up from before continuing with payment to know where to send the completed order for preparation. The user will be able to start the order at the location by pushing a "start" button. The user will get to know how long their order will take so they can press the “start” option at the right time (See the below section on Order Time).

**Order Time:**
*(M)* Before payment, the user must be presented with a way to select by what time they want their order finished. They should be able to select a time in the future when their selected store is open to schedule their order or be presented a "start" button, which starts the order when the user presses it. 
- If the user gave their location as mentioned in the above section, then the order will be started automatically if the app detects that the user is enroute.
- If the selected store is not open, the user should be able to see the "start" button, but not use it. In that case, the user should only be able to schedule a time for their order to be ready. 
- If the selected store is open, the user should be shown an estimate for how long their order should take to complete. The order should be started whenever the user hits the "start" option or before the scheduled order time by the amount of time it will take to prepare the order. This ensures the customer gets their order when they ordered it. 
- If the amount of time it would take to prepare the order is more than the amount of time before the selected store closes, then the "start" button should be impossible to press (e.g. be grayed out).

**Inventory Tracking and AI:**
*(M)* To prevent a CodePop location from running out of ingredients, an AI will keep track of how popular certain ingredients are in each CodePop store and the rate at which they are being used. When an ingredient is estimated to start running low based on current usage trends from each individual location, the AI will notify the manager of the respective store to order more of it. This check must happen at least once per day to ensure each store is always stocked, and the AI will notify the manager if less than two days' worth of estimated stock are currently in the store.
- *(M)* When the manager is notified of the low stock, they must be able to coordinate with the supply hub of their region to prevent over-ordering stock.
- *(C)* The AI should also be able to track what stock is already at a supply hub or stock that is being delivered to a supply hub in order to simplify the process of ordering for the manager or whoever has the ability to order stock for their store. The AI should notify the manager with the notification that stock is getting low that the stock should either be ordered from a supplier or if the stock should be sent from the supply hub.

**Customer Support Chatbot:**
*(S)* In order to improve the user experience, an AI chatbot should be accessible to the user. This chatbot will accept user queries and provide feedback in under two seconds to keep the user from waiting too long and should maintain an uptime of 99% or higher. The chatbot will handle problems the user may have, such as wanting a refund or a drink remade.
- If the AI detects words in the user's prompt such as "refund" or "return", then it will ask if the user wants a refund. Refunds are only available for orders whose drinks have not started being made. If the order is eligible and the user says yes, then the AI will guide the user through getting a refund. A human must be involved in the process of getting a refund to prevent the support chatbot from making a financial error.
- If the AI detects words in the user's prompt such as "redo", "remade", or "remake", then it will ask if the user wants their order remade. If the user says yes, then the AI will ask if the user wants the order remade at the same location they ordered from. If they agree, then the AI will automatically send an order to the location and give the user an estimate on when the order should be done. This should be done without charging the user again.

### Non-functional Requirements

**Responsive:**
*(M)* Responsive: The application must be responsive, providing an optimal user experience across a variety of devices, including desktops, tablets, and mobile devices, with seamless adaptation to different screen sizes and orientations.

**Error Messages:**
*(M)* The application must provide clear, informative error messages for user interactions, invalid inputs, and system errors. Error messages should be concise, easy to understand, and where applicable, include suggestions for resolution.

**Cross Browser Capability:**
*(S)* The application must be compatible with the latest versions of major browsers, including Chrome, Firefox, Safari, and Edge, ensuring consistent functionality and user experience across all platforms.

**Security:**
*(M)* All sensitive data, including user credentials and payment information, and location data, must be encrypted using industry-standard encryption protocols, such as TLS (Transport Layer Security). Additionally, the application should adhere to best practices for secure coding and data handling to ensure the protection of all user information.

**Scalability:**
*(S)* The application must be designed to scale efficiently, handling an increasing number of user transactions and data volume without performance degradation, ensuring a consistent user experience.

**Availability:**
*(C)* Orders can only be placed when the store is open, but scheduled ordering is supported. The application must maintain an uptime of at least 99.9%, ensuring reliable access for users. While the store is closed, users can schedule orders to be processed once the store reopens.

**Maintainability:**
*(M)* The codebase must be modular, well-documented, and adhere to established coding standards to facilitate ease of maintenance, updates, and troubleshooting. This includes clear comments, structured code, and comprehensive documentation. Additionally, all dependencies, libraries, and frameworks used in the application should be kept up-to-date to ensure security, compatibility, and optimal performance.

**Accessible:**
*(S)* The application must comply with Web Content Accessibility Guidelines (WCAG) 2.1 to ensure that users with disabilities can navigate and use the application effectively. This includes avoiding problematic color combinations, such as red and green, and providing alternative text labels for color-based indicators.

**Reporting:**
*(S)* The system should include features for inventory management. It must automatically notify the manager when items are out of stock and generate detailed reports that can be sent to the developer for further analysis. Additionally, the system should provide the manager with financial reports, offering insights into revenue. This will ensure timely restocking, help in identifying inventory trends or potential issues, and provide a clear understanding of the store's financial performance

**Peer-to-Peer Synchronization Speed**
*(M)* Store locations must communicate directly with peer stores within their region to sync inventory and supply status without routing through a central server. Regional status updates must synchronize across local stores within 5 seconds under normal network conditions.

**Fault Tolerance &amp; Offline Autonomy**
*(M)* Each store location must maintain full ordering and operational capability during network outages. Upon network restoration, store nodes must automatically reconcile supply state and order history with neighboring store nodes and regional supply hubs.

**Automated Fail-Safe Enforcement**
*(M)* The system must automatically enforce machine safety constraints, immediately shutting down any automated drink machine operating under a `"warning"` status if the maximum permitted operational time threshold expires without completed service.

**Route Optimization Latency**
*(S)* The travel optimization module for `repair_staff` must calculate and render the most time-efficient routing schedule across assigned store locations within 3 seconds for up to 50 scheduled repair stops.

**CSV Import Ingestion &amp; Validation**
*(M)* Ingestion modules for `repair_staff` machine maintenance records and `logistics_manager` supply usage trends must parse, validate, and store CSV files containing up to 10,000 records within 2 seconds.

**CSV Error Reporting**
*(M)* Any invalid entry in uploaded CSV files (such as invalid machine status codes, incorrect address formats, or malformed dates) must be caught during parsing with precise line-by-line error messages without corrupting existing database state.

**Geographic Radius Calculation Accuracy**
*(S)* Supply hub logistics calculations must accurately verify and enforce the 1,000-mile max delivery distance constraint between supply hubs and stores across all 7 designated regions.

**Strict Role-Based Store Boundaries**
*(M)* System authorization must strictly enforce data isolation at the store level. Local `admin` and `manager` roles must be restricted to accessing data for their assigned store only. Nationwide visibility must be restricted to `super_admin` accounts.

**Multi-Store User Access Continuity**
*(M)* User account profiles and preferences must remain globally accessible across all store locations nationwide, allowing users to receive store suggestions based on current proximity or preferred pickup location.

**Nationwide Store Node Scalability**
*(S)* The decentralized system architecture must scale horizontally to support hundreds of active store locations across all 7 regions without experiencing performance degradation or requiring centralized database locks.


### Business Requirements

**As Little Human Input as Possible:**

- Almost everything about the way the business is run, at least from the perspective of the user (particularly the stores and app) should be machine run.
- Each manager must be able to effectively run their own store.
- Most store locations will not have a human worker, but rather just the soda-making robots.
- When picking up their drink, the customer must not be required to interact with another human. The sole requirement for a customer to pick up their drink must be to input an order code given to them at checkout into the pickup cooler.

**Payment System:** *(M)*

- The app must have a method of processing payments whenever an order is placed, and ensuring that each payment has been properly received by the system before the drink begins being made at a store.
- If the customer cancels their order *before* the drink begins being made, a refund must be processed and sent to the customer. No refund is given once the drink has been made.
- A system must be implemented to track revenue and spending for each location.

**Flavor Syrup Tracking System:** *(M)*

- There must be a system that allows authorized users (super admins, admins, and managers) to remotely check levels of each syrup and add-in at their respective locations.
- Warnings to order new inventory must be sent to the manager whenever a syrup or add-in gets low.
- The app must have an analytics feature that can learn how much a syrup or add-in is used at each location in order to give the authorized user an estimation of how much of that syrup or add-in should be ordered for the upcoming month.

**Order pickup tracking system:** *(S)*

- Each store should have a system that keeps track of the amount of time that each drink that has already been made has been sitting in a pickup cooler to prevent coolers from getting full.
  - The system should be able to analyze the volume of orders received at each store location over time to determine how many pickup coolers a particular location should have.
  - On the customer side, if the number of available pickup coolers gets low, the system should send a notification to the user's instance of the app to remind them to pick up their order.
  - On the store side, if pickup coolers are filling up, order fulfillment should be slowed or halted until other customers pickup existing orders.
    - After a certain amount of time (perhaps an hour), older orders should be thrown out to make room for new orders. The app should warn customers that if they do not pick up their order in a timely manner, the drink may be thrown out and no refund will be granted.

**Manager Dashboard:** *(M)*

- The app and web app must both feature dashboards for the store managers to access. The dashboards will contain relevant and up-to-date information on the status of the store. Admin and super admin accounts should also be able to access the same information on these dashboards. Note that mentions of "managers" in the points below also refer to admins and super admins.
- Managers must be able to view syrup levels at their store.
- Managers must be able to view machine status from within the dashboard to verify that everything is functioning properly.
- The dashboard must show a grid of all available sodas, syrups, and add-ins at a store and their respective levels. Managers must be able to sort this grid by how much of each remains (by percentage).
- The dashboard must display a grid with each cooler alongside their full or empty status. If a cooler is full (in-use), the grid must display the amount of time the drink has been sitting in the cooler.
- The dashboard must display a list of the orders that have been processed at the store. Orders that are "in-progress" or being fulfilled at a later time must be displayed at the top of the list. Managers must also be able to view past orders, including whether or not they were canceled, picked up, or thrown out.
- The manager must be able to view current revenue information for their store within the dashboard.
- The dashboard must display the average time between a drink being made and picked up by the customer as well as the stats of how long people are waiting to receive their order (i.e., how long it takes a drink to be made).

**Logistics Manager Dashboard:** *(M)*

- The app and web app must feature a dashboard for logistics managers to be able to view the same information that managers can manage, but logistics managers must be able to access this information for local stores in their region.
- Logistics managers must be able to manage the routing of supplies used by stores they manage using the dashboard.
- The dashboard must let the logistics manager import a CSV file of supply usage history (store, supply item, date, quantity used) and view a forecast of each store's usage of each supply item for the upcoming month.
- The forecast must come from a seasonal time-series model (such as Prophet or SARIMA), since syrup consumption is seasonal. A large language model must not be used for forecasting.
- The same forecasting model should also serve the store-level low-inventory prediction in Inventory Tracking.
- The logistics manager dashboard must be able to update or create supply schedules based on supply usage patterns for the locations they manage using the dashboard.

**Repair Staff Dashboard:** *(M)*

- The app and web app must feature a dashboard for repair staff to be able to view the status of machines as well as machine repair/maintenance schedules for these machines they are in charge or at store locations they manage.
- The dashboard must allow repair staff to import repair schedules from a CSV file, which should include store location, machine type, the date the machine began being operational, machine status, and the date that status was recorded.
- The dashboard should keep track of the maximum time a machine with a warning can remain operational before shutting down without being serviced.

**AI Help Bot:** *(C)*

- The app could have an AI chatbot that helps customers with issues that they may be having with the app.
- The help bot should be able to resolve most customer service needs.
- The help bot built into the app should also be able to design a drink for the customer.
- The help bot should have thorough knowledge of how the app works and what features it does and does not have.
- The help bot could be able to view certain information about the user's account, particularly favorite drinks and order history. However, the help bot should *never* be able to view the user's personal information, including contact and payment information.
- The help bot must not be able to manage payments or issue refunds.

**Member Loyalty Program:** *(C)*

- The app could have a program that allows an authenticated (logged-in) user to earn points every time they purchase drinks.
- Users can use their points to order free drinks.
- As users earn points, they could "level-up" to incentivize saving their points.
- Larger drinks or drinks with more add-ins will cost more points than smaller sizes or drinks with few or no add-ins.
- The number of points users earn will be equivalent to 10% of the money spent on a drink. For example, if a user spends $5.00 on a drink, they should get back 50 points. Purchasing the same drink with points would then cost 500 points. This could be considered the same as having a 10-drink punch card, assuming each drink the user buys costs the same amount.
- As with the payment system, the system must ensure that the proper number of points have been deducted from the customer's account before a drink order begins fulfillment at the store. If the user cancels their order before the drink is made, points will be refunded to their account.

**Social Media:** *(C)*

- Whenever a user favorites or orders a drink, there could be a link to post the drink configuration on social media (i.e. X, Instagram, Facebook). The post will also include a link to download the CodePop app. This will generate free marketing for the service.

### User requirements
**Account creation:** *(M)*
- One account must work at every CodePop location in the country. Someone who made an account in Utah must be recognized at a store in a different state without making multiple accounts.
- Because accounts hold payment information, payment history, and location history, access to an account must be protected against unauthorized use.

**Profile management:** *(M)*
- A change made from one location must also need to be applied everywhere the user orders, not just at the store they were at when they made it.
- User must be able to set or change their preferred location, which can be the new default store for their orders.
- User must be able to change their password if they end up forgetting it. 

**Favorite drinks:** *(M)* 
- Users must be able to save drinks they want to order again and reorder them with a tap of a button, without having to rebuild the customization.
- Users saved drinks belong to their own account rather than to a store, so a favorite drink must be orderable at any location that has the specific ingredients for their order.
- If a specific location cannot make a saved drink, the user must be told before they pay.

**Edit preferences:** *(S)* 
- Users should be able to record which sodas, syrups, and add-ins they like and dislike, so that the AI stops generating drinks they will not order.
- Preferences should apply to the users account everywhere, not per store.

**First-time user tutorial:** *(S)* 
- New users should be walked through ordering and customization the first time they use the app.
- The tutorial should cover the parts that are different from a normal drink app, especially the AI drink generation and the timing of when a drink starts being made.

**Choose time for drink to be ready:** *(S)* 
- Users should be able to put down a time on when they want their drink ready instead of having the app work it out as soon as they get it from their location.
- This covers users who will not share their location and users ordering ahead for a set time, so they could skip the wait and get their order as soon as they come in.
- The time should also be used when deciding which store can realistically fill the order.

**Rate drinks:** *(S)* 
- Users should be able to rate drinks they have ordered.
- Ratings should improve future recommendations for that user and help other customers judge which drinks are worth trying.
- If users does give a low rating support should try and reach out to them or reply to their reviews about any concerns or problems they had either with the app or the drink.

**Chat functionality with AI support staff:** *(C)* 
- Users should be able to get help without a person being there.
- Most locations have no staff, so a customer with a failed order or a broken machine has nobody to ask and needs another way to resolve it.
- Users should have an option to talk to real customer support through a phone call if they are frustrated with the AI.

**Loyalty program:** *(C)* 
- Regular customers should earn something back for ordering often.
- They should be able to gain points, and those points should be redeemable at any location, since a customer's relationship is with CodePop and not with one store.
- These points cannot be used at any other store other than CodePop.

**Social media functionality:** *(C)* 
- Users should be able to share their drinks they have created.
- Sharing brings in new customers at no cost.
- Non-users could click on the share link, and they should be taken to CodePop with a prompt to create an account. Once an account is created, and have followed the tutorial, they should be able to load the shared link from the user she got the link from automatically.

**Store selection:** *(M)*
- The app must suggest which store a user should order from based on their current location, so they do not have to work out which locations are nearby or which one can have their drink ready in time.
- The suggestion must be based on either the users current location together with their pickup time, or their preferred location.
- Users must be able to override the suggestion and pick a different store location.

### User Roles
**Manager:**
- Runs one store and can access that store's information only.
- Needs to see inventory, complaints, revenue, machine status, and order flow for their store.
- Needs the system to notify them when something needs attention rather than having to go check for it.
- Can issue refunds when needed.

**Account User:**
- A customer with an account can access their own information from any store location.
- Preferences, favorites, and order history are saved and follow them to any store.
- Gets drink suggestions based on their own preferences and past orders.
- Has the full set of ordering, customization, and payment features.

**General User:**
- A customer using CodePop without an account.
- Can order drinks on a one time without an account, their order history, and drink preferences are not saved.
- Gets randomized drinks based on popular flavors rather than personal preferences.

**Admin:**
- Manages user account data.
- Can update, remove, or unlock user accounts.
- Can add manager accounts and grant permissions

**Super Admin:**
- Can access everything an admin can access, but for any store in any region.
- Manages accounts and permissions across the whole system.

**Logistics Manager:**
- Handles supply for a region and can access the store data, including current stock for all the stores in that region.
- Also has access to data from the supply hub or hubs they manage.
- Keeps stores stocked using local store supplies, local suppliers, and at least one of the seven supply hubs.
- Needs to know how supplies are being used rather than guessing, and to set supply schedules that match real usage.

**Repair Staff:**
- Handles machine upkeep at the store locations they manage.
- Needs to know the current condition of every machine they are responsible for.
- Needs repair schedules that reduce travel between all locations.

### MoSCoW Analysis
**Must haves:**
- Multiple stores must be supported
- Stores must communicate with other stores
- Stores must communicate with supply locations
- The multi-store support must be decentralized
- Super admins can access any store
- Maintenance team access and keep track of the maintenance schedule
- Must support at least seven supply hubs
- Supply hubs must supply stores within their own region
- Supply hub regions must span within 1,000 miles.
- Supply hubs must be able to coordinate supplies with stores in their region and with other supply hubs within 1,000 miles
- Logistics managers must be able to manage supply hubs
- Logistics managers must be able to manage supply routing
- Logistics managers must be able to forecast supply usage with a seasonal time-series model
- Logistics managers must be able to create or update supply schedules
- Repair staff must be able to view every assigned location
- Repair staff must be able to import repair schedules from a CSV
- Machines must report one of seven statuses, and each status must be handled as follows:
  - `normal`: The machine is operating with no known issues.
  - `repair-start`: Servicing has started and the machine is offline.
  - `repair-end`: Repair work is complete and the machine returns to service.
  - `warning`: A non-critical issue, the machine stays operational but needs repair soon. It may keep operating only up to the maximum permitted warning time, after which it must be shut down automatically until serviced.
  - `error`: The machine must be repaired within one week of the error status being recorded.
  - `out-of-order`: The machine is not operational and cannot fill orders until it is repaired.
  - `schedule-service`: The machine must be serviced within one month of the status being recorded.
- Every machine must be serviced at least once within the maximum permitted service interval, regardless of status.
- Repair staff must be able to track store addresses, statuses, type, dates, etc.
- Repair schedules must reduce travel times for repair staff
- Super admins must be able to access all information in any store
- Admins and managers must only be able to access their own store's info
- Users must be able to access their own information from any store
- Customers must be recommended a store from their current location
- Dashboards must be available to view roles: Logistics Manager, Repair staff
- Test data must meet the requirements in the Test Data section below.



**Should haves:**
- Stores respond quickly for super admins
- Visualizations should be supplied for supply routes
- Easy to use interface for logistics managers to view supply usage patterns
- Easy to use interface for repair staff to use to see upcoming, overdue, warning, and critical repairs.
- CSV importing and exporting system for schedules and supplies
- Indicators for when supplies must come from another store, supplier or hub


**Could haves:**
- In depth visualization system for stores and hubs
- Notifications for repair staff
- Supply charts and trends analysis
- Advanced filters
- Export reports
- Dashboard summaries


**Will not haves:**
- Refunds after a drink has been made. A wrong drink can be remade, but not refunded.

### Test Data

*(M)* The system must be tested against a seeded dataset that reflects the real multi-store, multi-region setup. The test data must include:

**Supply hubs and regions**

| Region | Hub city | logistics_manager account | Supplies stocked at hub |
|---|---|---|---|
| A | Chicago, IL | 1 | Yes |
| B | New York, NY | 1 | Yes |
| C | Logan, UT | 1 | Yes |
| D | Dallas, TX | 1 | Yes |
| E | Atlanta, GA | 1 | Yes |
| F | Phoenix, AZ | 1 | Yes |
| G | Boise, ID | 1 | Yes |

- Each hub must have a recorded location (city and coordinates) so the 1,000-mile delivery limit between hubs and stores can be tested.
- Each hub must have a logistics_manager account and a starting stock of supplies.

**Stores**
- Region C must have 20 stores.
- Each region neighboring Region C must have at least 5 stores within 200 miles.
- Each store must have a recorded location, a manager account, and starting inventory.

**Repair staff and machines**
- Region C must have a repair_staff account assigned to its stores.
- Store machines must cover all seven machine statuses (normal, repair-start, repair-end, warning, error, out-of-order, schedule-service), so the error and schedule-service deadlines and the warning shutdown can be tested.

**Users**
- At least one account_user and one general_user, so cross-store account access and accountless ordering can be tested.

### Use case stories 
**Customer user stories:**

As a first-time customer, I want a tutorial on where to find all my options and how to use them so I can order my drink.

As a customer, I want to be able to view randomized drinks so I can be inspired to make a drink I'll like.

As a customer, I want to be able to browse pre-made drinks from a menu so I know what I want to order.

As a customer, I want to be able to view a seasonal or promotional menu so that I can order interesting and fitting drinks.

As a customer, I want to be able to browse all available mix-ins, syrups, creams, and sodas so that I can plan my custom drink.

As a customer, I want to be able to craft my drink from all available customization options so I can order a drink I want.

As a customer, I want to be able to add preferences like "no ice" so that I enjoy my drink to the fullest.

As a customer, I want to be able to put all my orders into a 'cart' so that I don't have to order multiple times.

As a customer, I want to be able to cancel my order if nobody has started making it to avoid accidental purchases.

As a customer, I want to be refunded if I cancel before my drink is made so that I don't pay for a drink I no longer want.

As a customer, I want to be able to request a remade drink if mine is not what I ordered so that I get the drink I wanted.

As a customer, I want to be able to give my phone number with my order so that I can be notified when my drink is ready.

As a customer, I want to be able to choose which store I am ordering from so my drink will be available near me. 

As a customer, i want to be able to give a "start" signal to the store so that I don't need to give my geolocation to the store.

As a customer, I want to be able to set a pickup time so that I don't need to give my geolocation to the store.

As a customer, I want my drink to be ready for me by the time I make it to the store so that I don't have to wait around. ***** uses geolocation *****

As a customer without an account, I want to be able to checkout without a password so I can see if I like the store.

As a customer without an account, I want to be able to sign up for an account so that I can access account customer privileges.

As a customer without an account, I want to be able to sign up for an account after I order so that I can see if I like the store before signing up.

As a customer making an account, I want the post-checkout signup to auto-populate the name and phone number I put in in order to save me time.



**Account customer user stories:**

As a customer with an account, I want my account and data to be secure so that my payment info and location is not stolen.

As a customer with an account, I want to receive notifications even if I don't provide a phone number so I don't have to give the store my phone number.

As a customer with an account, I want to be recommended drinks that I might like based off of my past orders so I can find new drinks to try. 

As a customer with an account, i want to be able to save my preferences so I don't need to manually re-enter them.

As a customer with an account, I want to be able to rate the drinks I've ordered so that I know whether or not to order it again.

As a customer with an account, I want to be able to give feedback on my order so that drinks I don't like can be improved.

As a customer with an account, I want to be able to save my favorite drinks so I can order them easily in the future.

As a customer with an account, I want to be able to 'dislike' ingredients so that I am not recommended drinks I won't like.

As a customer with an account, I want to be able to 'like' ingredients so that I am more likely to get those ingredients from the drink randomizer.

As a customer with an account, I want to be able to share my drinks on social media so that I can start or participate in trends. 

As a customer with an account, I want to be able to add payment options to my account so I can pay through the app when I order my drinks.

As a customer with an account, I want to be able to set specific stores as default locations for my orders so that I don't have to manually pick the same store every time I order near it.

**On-site preparation stories (pending customer clarification)**

As a staff member, I want to see how long all the ordered drinks will take to make so I can make them at the right time.

As a staff member, I want to see when the ordered drinks will be picked up so I can make them at the right time.

As a staff member, I want to be able to see how long a made drink has been available for pickup so that abandoned drinks can be dealt with.

As a staff member, I want to see the ordered drinks' mix-ins, sodas, flavors, cream and preferences so I can make them correctly.

**Repair staff user stories**

As a repair staff member, I want to see what the status of all the machines I use is so that I know if they are running.

As a repair staff member, I want a machine maintenance schedule so I know when to repair them.

**Manager user stories**

As a manager, I want to see the feedback my store gets so I can fix problems and keep customers happy.

As a manager, I want to be notified when inventory runs low so that I can order more.

As a manager, I want to be notified about machine status so I can dispatch repair staff to fix issues.

As a manager, I want to be able to view revenue and order flow for the store to ensure our store is running smoothly.



**Admin user stories**

As an Admin I want to be able to add manager accounts to the store I Administrate so they can take care of it.

As an Admin I want to be able to manage accounts tied to the store I administrate so that I can add, remove, and grant permissions to managers.

As an Admin, I want to be able to send appeals to a Super Admin in regards to users I do not have authority over but may interact with like Logistics Managers.

As a Super Admin, I would like to be able to manage all accounts in my region so that I can ensure accounts and privileges are being used appropriately.

As a Super Admin, I want to be able to receive appeals from admins regarding actions they want taken, but that are outside their jurisdiction, to ensure that accounts and privileges are not being misused at high levels.

**Logistics Manager user stories**

As a Logistics Manager, I want to be able to send supplies to stores in my region so I can keep them well stocked.

As a logistics manager, I want to be able to Access supply hubs in my area to see what they have so that I can make informed decisions.

As a logistics manager, I want to be able to see how long it will take to receive supplies from my supply hub so I can make informed decisions.

As a logistics manager, I want to be able to order stock from local suppliers if the supply hub is insufficient so stores do not suffer downtime.

As a logistics manager, I want to be able to access data on how fast CodePop stores use supplies so I can make good supply schedules.

**General system stories**

As a user, I want the app to be accessible according to WCAG standards so that I can use it.

As a user, I want my information to be secure so that my privacy is safe.

As a user, I want the app to look clean so that I can find the option I'm looking for.



**Use Case Diagrams**
Use cases describe the interactions between CodePop users and the system that allow users to accomplish meaningful goals. The use cases identified for the existing CodePop application are primarily divided between customer interactions and administrative interactions. The current application supports customer account creation and authentication, drink creation and AI-assisted drink generation, shopping-cart management, ordering and payment, drink pickup, customer service, refunds and remakes, ratings, and drink preferences. The application also provides an administrative dashboard for managing user accounts.

The following use cases represent the primary interactions documented in
the existing CodePop application. They will serve as the basis for the
use case diagrams developed during the design phase.

CodePop
| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-01 | Create Customer Account | User | The user creates a CodePop account by providing the required account information. |
| UC-02 | Authenticate | User | The user logs into CodePop using their account credentials. |
| UC-03 | Manage Session | User | The user logs out of their CodePop account. |
| UC-04 | Create Custom Drink | User | The user creates a drink by selecting a size, ice preference, soda, and available ingredients. |
| UC-05 | Generate AI Drink | User | The user requests an AI-generated drink recommendation. |
| UC-06 | Modify Recommended Drink | User | The user modifies an AI-generated drink before adding it to an order. |
| UC-07 | Select Premade Drink | User | The user selects an available premade drink to add to an order. |
| UC-08 | Manage Cart | User | The user reviews, edits, or removes drinks from their cart. |
| UC-09 | Select Store | User | The user selects a preferred store or is provided with a suggested store based on their current location and preferred pickup time. |
| UC-10 | Place Order | User | The user completes checkout and submits payment for the drinks in their cart. |
| UC-11 | Coordinate Drink Pickup | User | The user provides or confirms the information needed to have an order prepared and retrieved. |
| UC-12 | Retrieve Drink | User | The user retrieves a completed drink from the designated pickup location. |
| UC-13 | Rate Drink | User | The user provides a rating for a purchased drink. |
| UC-14 | Save Drink Preference | User | The user saves a drink or drink characteristics as a preference for future use. |
| UC-15 | Request Refund | User | The user requests a refund for an order whose drinks have not started being made. Orders whose drinks have been made cannot be refunded. |
| UC-16 | Request Drink Remake | User | The user requests that a drink from an existing order be remade. |
| UC-17 | Request Customer Assistance | User | The user communicates with the CodePop customer service system to ask questions or submit complaints. |

#### Store Administration and Operations Use Cases

Administrative Use Cases
| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-18 | View Store Information | Admin / Manager | An authorized administrator or manager views information associated with their assigned store. |
| UC-19 | Manage Store Information | Admin / Manager | An authorized administrator or manager manages information for their assigned store. |
| UC-20 | View Store Orders | Admin / Manager | An authorized administrator or manager views orders associated with their assigned store. |
| UC-21 | Manage Store Orders | Admin / Manager | An authorized administrator or manager manages order information and processing for their assigned store. |
| UC-22 | View User Accounts | Admin / Super Admin | An authorized administrator views CodePop user accounts within their permitted scope. |
| UC-23 | Edit User Account | Admin / Super Admin | An authorized administrator modifies permitted information associated with a user account. |
| UC-24 | Delete User Account | Admin / Super Admin | An authorized administrator removes a user account within their permitted scope. |
| UC-25 | Access Cross-Store Information | Super Admin | A super administrator accesses information associated with any CodePop store location. |

#### Supply and Logistics Use Cases

| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-26 | View Supply Information | Logistics Manager | A logistics manager views supplies associated with stores and supply hubs within their management region. |
| UC-27 | Manage Store Supplies | Logistics Manager | A logistics manager manages supplies required by stores within their region. |
| UC-28 | Manage Supply Hub | Logistics Manager | A logistics manager manages a supply hub assigned to them. |
| UC-29 | Coordinate Supply Delivery | Logistics Manager | A logistics manager coordinates the routing and delivery of supplies to stores. |
| UC-30 | Coordinate Inter-Region Supply Delivery | Logistics Manager | A logistics manager coordinates supply deliveries between regions when the destination is within the permitted 1000-mile range. |
| UC-31 | Manage Local Supplier Supplies | Logistics Manager | A logistics manager coordinates supplies obtained from local suppliers for stores they manage. |
| UC-32 | Forecast Supply Usage | Logistics Manager | The system fits a seasonal time-series forecasting model (such as Prophet or SARIMA) to each store's supply usage history from the imported CSV file, and predicts daily usage of each supply item for the upcoming month. The logistics manager uses the forecast to create or update supply schedules (UC-33, UC-34). |
| UC-33 | Create Supply Schedule | Logistics Manager | A logistics manager creates a supply schedule based on supply usage information. |
| UC-34 | Update Supply Schedule | Logistics Manager | A logistics manager updates an existing supply schedule based on supply usage information. |
| UC-35 | Import Supply Usage Data | Logistics Manager | A logistics manager imports a CSV file containing supply usage data for analysis. |

### Machine Maintenance Use Cases

| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-36 | View Machine Status | Repair Staff | Repair staff view the status of machines at the store locations they manage. |
| UC-37 | Manage Repair Schedule | Repair Staff | Repair staff manage repair schedules for machines at the locations they are responsible for. |
| UC-38 | Import Repair Schedule | Repair Staff | Repair staff import repair and machine-status information from a CSV file. |
| UC-39 | Update Machine Status | Repair Staff | Repair staff update the recorded status of a machine. |
| UC-40 | Schedule Machine Maintenance | Repair Staff | Repair staff schedule maintenance for machines requiring service. |
| UC-41 | Optimize Repair Schedule | Repair Staff | Repair staff optimize machine repair schedules to minimize travel time while satisfying required service constraints. |
| UC-42 | Monitor Maintenance Requirements | Repair Staff | Repair staff identify machines requiring service based on machine status and maximum permitted service intervals. |

##### System and Infrastructure Use Cases

| ID | Use Case | Primary Actor | Description |
|---|---|---|---|
| UC-43 | Communicate with Regional Stores | Store System | A store communicates directly with other stores in its region without relying on a centralized CodePop server. |
| UC-44 | Communicate with Supply Hubs | Store System / Supply Hub | Stores and supply hubs exchange information necessary to coordinate supply delivery. |
| UC-45 | Identify Available Store | CodePop System | The system identifies an appropriate store based on the user's current location and preferred pickup time or the user's preferred location. |

#### User Role Access Requirements

| Role | Scope of Access | Primary Responsibilities |
|---|---|---|
| `super_admin` | All store locations | Access data for any store location. |
| `admin` | Assigned store | Access information for their own store. |
| `manager` | Assigned store | Access information for their own store and manage store operations. |
| `account_user` | Own information across stores | Place and manage orders, and save preferences and favorites that follow them to any store. |
| `general_user` | Current order only | Place orders without an account; nothing is saved. Not a stored role: a general user is any request without a login token, and proves an order is theirs with its pickup code. |
| `logistics_manager` | Assigned region and managed supply hub(s) | Manage supplies, supply routing, usage analysis, and supply schedules. |
| `repair_staff` | Assigned store locations | Manage machine repair and maintenance schedules for assigned locations. |


The use cases above represent user goals rather than individual interface
controls. For example, selecting "Add to Cart" is considered part of
managing a cart or placing an order rather than a separate top-level use
case.

Similarly, the individual steps involved in requesting a refund or drink
remake are considered part of the corresponding use case rather than
separate use cases.

The use case diagrams should identify the actors that initiate each use
case and the relationships between related use cases. Detailed technical
implementation, including user interface design, database operations,
API endpoints, and specific software components, is outside the scope of
the requirements model.

![Alt text](misc/useCaseDiagram_HighLevel_OverallSystem.png)
![Alt text](misc/useCaseDiagram_HighLevel_CustomerOrdering.png)
![Alt text](misc/useCaseDiagram_HighLevel_SupplyCoordination.png)
![Alt text](misc/useCaseDiagram_HighLevel_MachineMaintenance.png)
![Alt text](misc/useCaseDiagram_HighLevel_AdministrativeAccess.png)


#### Areas Requiring Additional Requirements Gathering

These questions still need an answer from the customer. Each one notes what it holds up.

1. **The 1,000-mile limit.** Is it straight-line or driving distance? 
2. **Neighboring regions.** Which regions count as neighbors of Region C? 
3. **Service limits.** What are the max time between service visits and the max time a warning machine can keep running? 
4. **Logistics managers per hub.** Does each hub get exactly one, can one manager run several hubs, or can several share one?
