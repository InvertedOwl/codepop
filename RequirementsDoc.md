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
*(M)* The user will pay for their soda(s) as soon as they submit their order either on the app or the website. If the cart is empty, no transactions will take place. If the user decides an order they have just recently paid for, they will get immediately reimbursed. The user should not be able to cancel their order once the drinks have been picked up. If the user wants a refund, refer to the Customer Support Chatbot section. To prevent theft, the user is given an order code after payment that they can input into their cooler at the location.  *(C)* There will also be an option to save credit/debit card or payment methods for future use. If the previous payment method is saved, a way to select it instead of entering payment details each time should be presented to the user.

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
- If the AI detects words in the user's prompt such as "refund" or "return", then it will ask if the user wants a refund. If the user says yes, then the AI will guide the user through getting a refund. A human must be involved in the process of getting a refund to prevent the support chatbot from making a financial error.
- If the AI detects words in the user's prompt such as "redo", "remade", or "remake", then it will ask if the user wants their order remade. If the user says yes, then the AI will ask if the user wants the order remade at the same location they ordered from. If they agree, then the AI will automatically send an order to the location and give the user an estimate on when the order should be done. This should be done without charging the user again.

### Non-functional Requirements

**Responsive:**
*(M)* 
**Error Messages:**
*(M)*
**Cross Browser Capability:**
*(S)* 
**Security:**
*(M)*
**Scalability:**
*(S)* 
**Availability:**
*(C)* 
**Maintainability:**
*(M)* 
**Accessible:**
*(S)* 
**Reporting:**
*(S)*

### Business Requirements

**As Little Human Input as Possible:**

**Payment System:** *(M)*

**Flavor Syrup Tracking System:** *(M)*

**Order pickup tracking system:** *(S)*

**Manager Dashboard:** *(M)*

**AI Help Bot:** *(C)*

**Member Loyalty Program:** *(C)*

**Social Media:** *(C)*

### User requirements
**Account creation:** *(M)* 

**Profile management:** *(M)* 

**Favorite drinks:** *(M)* 

**Edit preferences:** *(S)* 

**First-time user tutorial:** *(S)* 

**Choose time for drink to be ready:** *(S)* 

**Rate drinks:** *(S)* 

**Chat functionality with AI support staff:** *(C)* 

**Loyalty program:** *(C)* 

**Social media functionality:** *(C)* 

### User requirements
**Manager:**

**Account User:**

**General User:**

**Admin (us):**

### MosCow analysis
**Must haves:**

**Should haves:**

**Could haves:**

**Will not haves:**

### Use case stories 
**Account user stories:**

**General user stories:**

**Admin User stories**

**Manager User stories**

**General system stories**


**Use Case Diagrams**
