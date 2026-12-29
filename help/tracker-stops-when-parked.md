# My tracker stops when the vehicle is parked

**What you see:** messages arrive while you drive, then stop about 2 minutes after you park. The phone is on and has internet.

**Why:** to save battery, the app stops its normal messages when the phone stands still. It should then send a "heartbeat" every so often, but some phones hold that back.

**What to do** (Traccar Client on Android):

1. Open the app's settings and turn on **Advanced settings**.
2. Turn **Stop detection** off.
3. Turn **Wake lock** on.
4. Turn **Continuous tracking** off, then on again.

**Check it:** leave the phone still and locked for 15 minutes. A message should arrive about every minute.

**Good to know:** this uses more battery, so keep the phone on a charger in the vehicle.
