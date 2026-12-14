# Outage runbook

## About this document
Document NET-201, version 4.0. Owner: Network Operations. Last reviewed: November 2026. This runbook describes how the network team confirms, declares, communicates and closes an outage. It is for network engineers and the on-call engineer. It applies to every access node in the network.

## Confirming an outage
An outage is confirmed when monitoring shows more than 20 modems offline on the same node for more than five minutes, or when the node itself stops responding to the monitoring system. Check the node status page before doing anything else. A single modem going offline is a customer fault and is handled as a normal ticket. Do not declare an outage on one customer's report alone.

## Declaring an outage
The on-call engineer declares the outage and sets its severity. Severity 1 affects more than 500 customers or any emergency service line. Severity 2 affects 50 to 500 customers. Severity 3 affects fewer than 50 customers. If the number is unclear, choose the higher severity and lower it later. Open an incident record at the moment of declaring, and note the declaring time.

## Roles during an outage
The on-call engineer is the incident lead and makes the decisions. A second engineer works on the fix. A communications owner writes the customer and frontline updates, so the people fixing the fault are not interrupted. For severity 3, one engineer may do all three jobs.

## Communication
For severity 1, post a notice on the status page within 15 minutes and update it every 30 minutes until service is restored. For severity 2, post within 30 minutes and update every hour. For severity 3, a status page notice is optional. Send frontline teams a short summary and an estimated restore time as soon as one is known. Do not give a time you cannot support, and say "next update at" instead.

## Restoring service
Work through the checks in order and do not skip a step. Record each action and its time in the incident record as you go, so the review can rebuild the sequence.

First check power and uplink at the node. Look at the node status page for the power state, the uplink light and the alarm list. If the node has lost mains power, confirm that the battery backup has taken over and note how long it has left. If the node has lost its uplink, switch to the backup link and wait five minutes for the node to report in. If the backup link also fails, tell the incident lead at once, because the fault is then upstream and a restart will not help. If the node has power and an uplink but is not responding, perform a remote restart and wait ten minutes. Do not repeat the restart before the ten minutes are over, because the node needs that time to bring its ports back. If the node responds but only some modems return, check the port alarms and restart the affected ports one at a time. A port that drops again within five minutes of a restart has a physical fault and needs a technician.

If the remote restart fails twice, send a field technician. Give the technician the node name, the alarms seen, the actions already tried and their times. Update the estimated restore time for frontline as soon as the technician has an arrival time, and say "next update at" if the arrival time is not yet known. Keep the communications owner informed of each change so the status page and the frontline summary stay in step.

After each fix, confirm the result before moving on. Expected result: affected modems begin returning online within ten minutes of the fix. If fewer than half have returned after ten minutes, treat the fix as failed and go to the next check. Do not close the outage here. Closing follows its own rules and needs 15 minutes of stable service.

## Related maintenance
Before you declare an outage, check whether planned maintenance is open for that node. If it is, follow the node maintenance procedure instead, and do not declare an outage unless the work overruns its window.

## Worked example
At 6:40pm, monitoring shows 140 modems offline on one node for six minutes. The node does not respond. This is above the 20-modem threshold and affects 50 to 500 customers, so it is severity 2. The on-call engineer declares the outage, finds the uplink down and switches to the backup link. Modems begin returning at 7:05pm. The status page notice is posted at 7:00pm, within the 30-minute target.

## Closing an outage
Close the outage when all affected modems have been back online for 15 minutes. Record the cause, the start and end times and the number of customers affected in the incident record. Tell frontline that the outage is closed. For severity 1 and 2, hold a short review within five working days.
