# Line diagnostics and signal thresholds

## About this document
Document NET-202, version 3.2. Owner: Network Engineering. Last reviewed: October 2026. This guide explains how to read a customer line's signal readings and decide whether the line is healthy, marginal or faulty. It is for network engineers handling escalated tickets. The readings come from the modem status tool. The thresholds here are this network's own targets, which are stricter than the minimums in modem manufacturer guidance.

## Where the readings come from
Open the modem status tool for the customer's account and take a reading while the modem is online. Take it twice, ten minutes apart, as a single reading can be misleading. Record both in the ticket. Readings taken straight after a restart are not valid, so wait at least ten minutes.

## Downstream signal level
A healthy downstream signal at the modem is between -10 and +10 dBmV. A reading between -15 and -10, or between +10 and +15, is marginal and should be watched. Readings below -15 dBmV or above +15 dBmV are faults and suggest a faulty cable, a bad splitter or a loose connector.

## Signal-to-noise ratio
A signal-to-noise ratio above 35 dB is healthy. Between 30 and 35 dB the line is marginal and may show slow speeds in the evening. Below 30 dB the line is faulty and a technician visit is needed. A ratio that falls sharply when the weather is wet often points to water in a connector.

## Upstream power
Upstream transmit power should be between 45 and 51 dBmV. A modem transmitting above 51 dBmV is struggling to reach the node, which usually means a damaged cable between the home and the street. A reading below 45 dBmV is unusual, so take another reading before acting, as it may be a measurement error.

## Error counts
Uncorrectable errors should be zero or close to it. More than 100 uncorrectable errors in an hour means the line is faulty even if the signal levels look healthy. Correctable errors are normal and can be ignored unless they rise sharply over a day. Error counts that climb only in the evening suggest a line problem that is worst at busy times.

## Reading the readings together
One bad number may be a measurement problem. Two or more bad numbers together, such as low signal-to-noise and high upstream power, are a strong sign of a real line fault. If the readings look healthy but the customer's speeds are poor, look at the node's load before blaming the line.

## Worked example
A customer on the Plus plan has evening slowdowns. Two readings, ten minutes apart, show a downstream level of +3 dBmV, a signal-to-noise ratio of 32 dB and upstream power of 47 dBmV. Uncorrectable errors are 180 in the last hour. The signal-to-noise ratio is marginal and errors exceed 100, so the line is faulty. Book a technician visit and attach both readings.

## What to do next
If any reading is out of range, ask the customer to check that connections are tight and that no splitter is fitted, then retest after ten minutes. If readings are still out of range, book a technician visit and attach the readings to the ticket. Expected result: the ticket holds two readings and a clear outcome of healthy, marginal or faulty.
