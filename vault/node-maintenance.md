# Network node maintenance procedure

## About this document
Document NET-203, version 2.5. Owner: Network Operations. Last reviewed: September 2026. This procedure covers planned work on access nodes: restarts, software updates and equipment changes. It is for network engineers. Unplanned faults are handled by the outage runbook instead.

## Maintenance windows
Planned work is done between 1am and 5am local time on Tuesday or Thursday. Customers on the node must be notified at least five working days before the work. Work outside a window needs approval from the Network Operations manager, and the reason must be written in the change record.

## Approvals
Every change needs an approved change record before work starts. Low-risk changes, such as a single node restart, need one approver. Changes that affect more than one node, or that involve a software update, need two approvers, including one who did not write the change.

## Before starting
Confirm that the change record is approved and that the window is open. Check that no outage is open in the same area and that the backup link is working. Take a copy of the node's current configuration and store it with the change record. Make sure a second engineer is on call and can reach you.

## Restarting a node
Restart one node at a time. Do not restart a node while a neighbouring node is offline. After a restart, wait ten minutes and confirm that at least 95% of modems have come back online before doing any more work. Record the time of the restart and the percentage of modems back.

## Software updates
Apply a software update to one node first and let it run for 24 hours. If the node is stable, update the others in later windows, no more than three nodes in the same window. Never update two neighbouring nodes in the same window.

## Rolling back
If fewer than 95% of modems are back online 30 minutes after the work, roll back. Restore the saved configuration, restart the node and confirm that modems return. Tell the on-call engineer and record the failed change. If the rollback also fails, treat the situation as an outage and follow the outage runbook.

## Worked example
A software update is planned for node 14 on Tuesday at 2am. The record has two approvers and customers were notified seven working days earlier. The configuration is saved, and the backup link is checked. After the update, 91% of modems return in 30 minutes. This is below 95%, so the engineer rolls back, 99% of modems return, and the change is recorded as failed.

## After the work
Update the change record with the finish time and the result. Tell the frontline team the work is complete so they can answer customer questions. If the work was rolled back, raise a new change record before trying again.
