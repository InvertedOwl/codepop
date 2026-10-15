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

### Main user flow

<!-- TODO: diagram -->

## User interfaces

### Accessibility

<!-- TODO: How the UI meets WCAG (color palette, screen readers, keyboard navigation, etc.). -->

### Flow and design for page layout

<!-- TODO: For each page, list its key elements, the functions it calls, and where it navigates. -->

#### Home Page

* TODO

#### Sign-In Page

* TODO

#### Sign-Up Page

* TODO

#### Account User Home Page

* TODO

#### Complaints Page

* TODO

#### Drink Design Page

* TODO

#### Cart Page

* TODO

#### Payment Page

* TODO

#### Confirmation Page

* TODO

#### Manager Dashboard

* TODO

#### Admin Dashboard

* TODO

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

* TODO: List functions

#### User Management Module

The User Management Module is split into the three services described in the High-Level Design: the User service, the Authentication service, and the Recommendation service. Every function checks the role of the user calling it as well as the store scope they have access to via their login token rather than values the app sends to prevent manipulation of these values or malicious injection. "Admin for the user's store" means the target user's `homeStoreId` is one of the admin's StaffAssignment stores.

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
| **Returns** | The User (id, username, decrypted email, role, homeStoreId, preferredStoreId, isFrozen, dateJoined, lastLogin) and a list of their Preferences (ingredientId, preferenceType). Never returns `password` or `emailHash`. |
| **Errors** | User not found; caller not permitted |

###### CreateUserAccount

```js
CreateUserAccount(Username : string, Password : string, Email : string, Role : string = "account_user", Preferences : Preference[])
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `Username`, `Password`, `Email`; `Role` (defaults to `account_user`); `Preferences`: a list of (ingredientId, preferenceType) pairs |
| **Permissions** | Anyone can create an `account_user`. An admin can create a `manager` for their own store. Only a super_admin can create other staff roles (logistics_manager, repair_staff, admin, super_admin). |
| **Behavior** | 1. Checks the password strength and that the username and `emailHash` are unique <br> 2. Hashes the password (PBKDF2/Argon2), encrypts the email, and stores the email's `emailHash` <br> 3. Creates the User row with `homeStoreId` and `dateJoined` set <br> 4. Adds a Preference row for each preference <br> 5. For staff roles, adds the StaffAssignment row and writes an AuditLog entry <br> 6. Calls `SendConfirmationEmail()` |
| **Returns** | The new User, or an error |
| **Errors** | Username or email already in use; weak password; invalid role; caller not permitted |

###### EditUser

```js
EditUser(UserID : int, Username? : string, Password? : string, Email? : string, Role? : string, Preferences? : Preference[])
```

| | |
| :---- | :---- |
| **Service** | User service |
| **Parameters** | `UserID`; every other parameter is optional, and only the fields that are given are changed |
| **Permissions** | The user themselves (all fields except `Role`); an admin for the user's store; a super_admin. An admin who needs a change outside their authority (e.g., on a logistics_manager account) submits an Appeal instead. |
| **Behavior** | 1. Searches for the user in the User table <br> 2. Updates each field that was given. A new password is re-hashed. A new email is re-encrypted, its `emailHash` is recomputed, and it must be confirmed again. <br> 3. If `Preferences` is given, replaces the user's Preference rows with the new list <br> 4. Writes an AuditLog entry with the before and after values for role changes and changes made by an admin |
| **Returns** | The updated User, or an error |
| **Errors** | User not found; username or email already in use; invalid role; caller not permitted |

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
| **Behavior** | 1. Looks up the user by username, or by `emailHash` if an email was given <br> 2. Verifies the password against the stored hash <br> 3. Rejects frozen accounts and accounts whose email is not confirmed <br> 4. Updates `lastLogin` <br> 5. Issues a signed login token (JWT) that every store node accepts, so the user stays signed in when they reopen the app |
| **Returns** | The login token, the user's id, and their role |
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
| **Behavior** | 1. Reads the user's role <br> 2. Maps the role to the interfaces it may open (e.g., manager → manager dashboard; admin → admin dashboard for their store; super_admin → super admin dashboard) <br> 3. Adds the stores or region the dashboards are limited to, from StaffAssignment or `regionId` |
| **Returns** | A list of interfaces and the stores or region each one covers |
| **Errors** | User not found |

###### SetUserFrozen

```js
SetUserFrozen(UserID : int, Frozen : bool)
```

| | |
| :---- | :---- |
| **Service** | Authentication service |
| **Parameters** | `UserID`: the account to freeze or unfreeze; `Frozen`: true to freeze, false to unfreeze |
| **Permissions** | An admin for the user's store; a super_admin. Any other admin request goes through an Appeal. |
| **Behavior** | 1. Sets `isFrozen` on the user <br> 2. When freezing, revokes the user's login tokens so they are signed out <br> 3. Writes an AuditLog entry |
| **Returns** | True if the operation succeeded, or an error |
| **Errors** | User not found; caller not permitted |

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
| **Behavior** | 1. Searches the FavoriteDrink table for this user and loads each drink |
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
| **Behavior** | 1. Checks that the order belongs to the user and contains the drink <br> 2. Creates a Rating row, or updates the user's existing rating for this drink, since a user can rate each drink at most once |
| **Returns** | The saved Rating, or an error |
| **Errors** | Order does not belong to the user or does not contain the drink; rating out of range |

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
