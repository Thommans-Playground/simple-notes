Feature: UC-002 Admin access

  @AC-002-01
  Scenario: Only an admin passes an admin route
    Given a user without the admin role
    When they call an admin route
    Then the answer is 403

  @AC-002-02
  Scenario: An admin sees who has notes and how many
    Given users with notes
    When an admin opens the overview
    Then each is listed with a note count

  @AC-002-03
  Scenario: The overview shows no note content
    Given users with notes
    When an admin opens the overview
    Then no title or content is shown
