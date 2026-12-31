Feature: UC-001 Log in and out

  @AC-001-01
  Scenario: A login creates a session
    Given a person with an account
    When they complete the login
    Then they have a session and the app knows who they are

  @AC-001-02
  Scenario: A login from another browser is refused
    Given a login started elsewhere
    When its reply arrives in this browser
    Then no session is created

  @AC-001-03
  Scenario: A login reply works only once
    Given a login reply that was used
    When it is sent again
    Then it is refused

  @AC-001-04
  Scenario: Changed roles take effect at the next refresh
    Given a logged-in person whose access token expired
    When they make a request
    Then their roles are read again

  @AC-001-05
  Scenario: A refused refresh ends the session
    Given a session Keycloak no longer accepts
    When they make a request
    Then they are logged out

  @AC-001-06
  Scenario: A session ends after 8 hours
    Given a session 8 hours old
    When they make a request
    Then they are logged out

  @AC-001-07
  Scenario: Logout ends both sessions
    Given a logged-in person
    When they log out
    Then the app and Keycloak sessions both end

  @AC-001-08
  Scenario: A visitor who is not logged in is refused
    Given no session
    When a protected route is called
    Then the answer is 401

  @AC-001-09
  Scenario: A token that fails a check is refused
    Given a forged, expired or misdirected token
    When it is presented
    Then it is refused

  @AC-001-10
  Scenario: Bearer tokens work only when switched on
    Given a valid token
    When it is sent while bearer tokens are off
    Then the answer is 401
