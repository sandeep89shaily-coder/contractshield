# Running a pilot

## Building the installer with your key in it

Optional. Without it the installer still builds and the statutory review works
perfectly; only the AI half asks the tester for their own provider.

1. Double-click **SET_PILOT_KEY.bat**, once
2. Double-click **MAKE_SETUP_EXE.bat**

To build without the key later, delete `pilot_credentials.json` from the folder.

### Before you do that, read this

A key inside the installer can be extracted by anyone who has the installer.
That is not a flaw in the packaging; it is what packaging is. So the protection
is not secrecy, it is blast radius:

- **A separate IAM user.** In AWS, create a new user, attach Bedrock invoke
  permissions only, nothing else. Never your main key.
- **A spend cap**, which the setup script asks for. It is enforced inside the
  product per installation: at the cap, the AI call is refused rather than
  made. An AWS budget alert only tells you after the money is gone.
- **Delete that IAM user the day the pilot ends.** Not the week after.

At roughly eight cents a review, a $25 cap is a few hundred reviews per tester.
Far more than a pilot needs and far less than an accident costs.

## Sending it

`Output\ContractShieldSetup.exe` is around 300 MB, so email will not take it.
Google Drive, OneDrive or WeTransfer.

Windows will show a blue "Windows protected your PC" screen because the
installer is not code-signed. The tester clicks **More info**, then **Run
anyway**. Nothing is wrong; Windows distrusts every unsigned installer. Tell
them in advance — a security warning nobody mentioned is where a pilot stops.

Code signing costs roughly $200–400 a year and is worth it before selling to
strangers. Not before a pilot with people who know you.

## What to send with it

Three lines, not a manual:

> ContractShield installer. Windows will warn you it is from an unknown
> publisher — click More info, then Run anyway. Once installed, open a contract
> in Word and press Review contract on the Home tab, or right-click a PDF and
> choose Review with ContractShield.

## What to watch for

The pilot is not testing whether the software runs. It is testing whether
someone prefers it to what they do now, and whether they would pay.

So the useful questions are about behaviour, not opinion:

- Did they use it a second time without being asked?
- What did they open it on — the documents you expected, or something else?
- Which findings did they act on, and which did they scroll past?
- Did anything it said turn out to be wrong?

The last one matters most. A single confidently wrong finding on a real file
costs more trust than ten correct ones earn.

## When the allowance runs out

The product says so and points at the statutory review, which costs nothing and
always works, and at configuring their own provider. A tester who configures
their own key is spending their own money from that moment — which is the right
answer, and it is also the clearest signal you will get that they want it.
