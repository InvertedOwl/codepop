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
- **Could Have *(C)*S:** Desirable features that are not essential but could add value to the application.
- **Won’t Have *(W)*:** Features that are not relevant or feasible at this stage.

In this document, these categories will be indicated with the following abbreviations added to each requirement for clarity:
- **M** for Must Have
- **S** for Should Have
- **C** for Could Have
- **W** for Won’t Have

These abbreviations will facilitate a clear and efficient understanding of the priority and scope of each requirement.

## Requirements

### Functional Requirements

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
**Customer  user stories:**

As a first-time customer, I want a tutorial on where to find all my options and how to use them so I can order my drink.

As a customer, I want to be able to view randomized drinks so I can be inspired to make a drink I'll like.

As a customer, I want to be able to browse pre-made drinks from a menu so I know what I want to order.

As a customer, I want to be able to view a seasonal or promotional menu so that I can order interesting and fitting drinks.

As a customer, I want to be able to browse all available mix-ins, syrups, creams, and sodas so that I can plan my custom drink.

As a customer, I want to be able to craft my drink from all available customization options so I can order a drink I want.

As a customer, I want to be able to add preferences like "no ice" so that I enjoy my drink to the fullest.

As a customer, I want to be able to put all my orders into a 'cart' so that I don't have to order multiple times.

As a customer, I want to be able to cancel my order if nobody has started making it to avoid accidental purchases.

As a customer, I want to be able to request a refund so that if something goes wrong, I don't waste my money.

As a customer, I want to be able to request a remade drink if mine is not what I ordered so that I get the drink I wanted.

As a customer, I want to be able to give my phone number with my order so that I can be notified when my drink is ready.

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

As a customer with an account, I want to be reccommended drinks that I might like based off of my past orders so I can find new drinks to try. 

As a customer with an account, i want to be able to save my preferences so I don't need to manually re-enter them.

As a customer with an account, I want to be able to rate the drinks I've ordered so that I know whether or not to order it again.

As a customer with an account, I want to be able to give feedback on my order so that drinks I don't like can be improved.

As a customer with an account, I want to be able to save my favorite drinks so I can order them easily in the future.

As a customer with an account, I want to be able to 'dislike' ingredients so that I am not reccommended drinks I won't like.

As a customer with an account, I want to be able to 'like' ingredients so that I am more likely to get those ingredients from the drink randomizer.

As a customer with an account, I want to be able to share my drinks on social media so that I can start or participate in trends. 

As a customer with an account, I want to be able to add payment options to my account so I can pay through the app when I order my drinks.

As a customer with an account, I want to be able to choose which store I am ordering from so my drink will be available near me. ***** does this have to be an account thing??? ******

As a customer with an account, I want to be able to set specific stores as default locations for my orders so that I don't have to manually pick the same store every time I order near it.

**Staff user stories**

As a staff member, I want to see how long all the ordered drinks will take to make so I can make them at the right time.

As a staff member, I want to see when the ordered drinks will be picked up so I can make them at the right time.

As a staff member, I want to be able to see how long a made drink has been available for pickup so that abandoned drinks can be dealt with.

As a staff member, I want to see the ordered drinks' mix-ins, sodas, flavors, cream and preferences so I can make them correctly.

As a  repair staff member, I want to see what the status of all the machines I use is so that I know if they are running.

As a repair staff member, I want a machine maintenance schedule so I know when to repair them.

** Manager user stories **

As a manager, I want to see the feedback my store gets so I can fix problems and keep customers happy.

As a manager, I want to be notified when inventory runs low so that I can order more.

As a manager, I want to be notified about machine status so I can dispatch repair staff to fix issues.

As a manager, I want to be able to view revenue and order flow for the store to ensure our store is running smoothly.



**Admin user stories**

As an Admin I want to be able to add manager accounts to the store I Administrate so they can take care of it.

As an Admin I want to be able to manage accounts tied to the store I administrate so that I can add, remove, and grant permissions to staff and managers.

As an Admin, I want to be able to send appeals to a Super Admin in regards to users I do not have authority over but may interact with like Logistics Managers. *****(Do users count? Their accounts should be global.)*****

As a Super Admin, I would like to be able to manage all accounts in my region so that I can ensure accounts and privileges are being used appropriately.

As a Super Admin, I want to be able to recieve appeals from admins regarding actions they want taken, but that are outside their jurisdiction, to ensure that accounts and privileges are not being misued at high levels.

** Logistics Manager user stories**

As a Logistics Manager, I want to be able to send supplies to stores in my region so I can keep them well stocked.

As a logistics manager, I want to be able to Access supply hubs in my area to see what they have so that I can make informed decisions.

As a logistics manager, I want to be able to see how long it will take to recieve supplies from my supply hub so I can make informed decisions.

As a logistics manager, I want to be able to order stock from local suppliers if the supply hub is insufficient so stores do not suffer downtime.

As a logistics manager, I want to be able to access data on how fast codePop stores use supplies so I can make good supply schedules.

**General system stories**

As a user, I want the app to be accessible according to WCAG standards so that I can use it.

As a user, I want my information to be secure so that my privacy is safe.

As a user, I want the app to look clean so that I can find the option I'm looking for.



**Use Case Diagrams**
