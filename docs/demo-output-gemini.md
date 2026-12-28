# Demo output with a real model

Produced by `python -m repair_agent demo` with `LLM_MODEL=google_genai:gemini-3.5-flash-lite`.
Wording and slot choices can vary slightly between runs. The offline run is in [demo-output.md](demo-output.md).

```text
Model: google_genai:gemini-3.5-flash-lite

V01  Asha Verma: [case 1] Presses 7
  Agent   : Hello Asha Verma, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: 7
  Agent   : Sorry, that is not one of the options.
  Agent   : Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: 1
  Agent   : Thank you, your visit is confirmed. I just need a few details for the technician.
  Agent   : What is wrong with your washing machine?
  Customer: The washing machine is not draining. Is there a visit charge?
  Agent   : The visit charge is ₹299. It is waived if you go ahead with the repair.
  Agent   : What is a landmark near your address?
  Customer: Near City Mall
  Agent   : Your visit is booked for 9 to 11 am. Does that still suit you?
  Customer: Yes, that works
  Agent   : All set. A technician will visit tomorrow, 9 to 11 am.
  => CONFIRM, auto: Customer confirmed 9 to 11 am.

V02  Rohan Mehta: [case 2] Does not answer
  Agent   : Hello Rohan Mehta, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: (no answer)
  Agent   : Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: (no answer)
  => HOLD, human: No answer after 2 attempts, so nobody is known to be home.

V03  Neha Kapoor: [case 3] Presses 1, then says "Actually, I will not be home"
  Agent   : Hello Neha Kapoor, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: 1
  Agent   : Thank you, your visit is confirmed. I just need a few details for the technician.
  Agent   : What is wrong with your microwave?
  Customer: Actually, I will not be home
  Agent   : Thanks for telling me. Is there another time tomorrow that suits you?
  Customer: I don't know yet
  Agent   : I have released tomorrow's slot. A colleague will contact you to arrange a new visit.
  => RELEASE, human: Confirmed, then said nobody will be home and gave no other time.

V04  Imran Sheikh: [case 4] Says "Come sometime after lunch, maybe"
  Agent   : Hello Imran Sheikh, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: 3
  Agent   : No problem, let us find another time. I need a few details first.
  Agent   : What is wrong with your air conditioner?
  Customer: AC is not cooling
  Agent   : What is a landmark near your address?
  Customer: Opposite Metro Pillar 42
  Agent   : What time tomorrow would you prefer?
  Customer: Come sometime after lunch, maybe
  Agent   : I have 4 to 6 pm free. Shall I book that?
  Customer: Not sure, let's see
  Agent   : I will ask a colleague to contact you and settle this.
  => HOLD, human: Preferred time is still unclear after asking twice.

V05  Divya Nair: [case 5] Asks for a slot that is already full
  Agent   : Hello Divya Nair, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: 3
  Agent   : No problem, let us find another time. I need a few details first.
  Agent   : What is wrong with your dishwasher?
  Customer: Dishwasher leaves plates dirty
  Agent   : What is a landmark near your address?
  Customer: Behind St. Mary's School
  Agent   : What time tomorrow would you prefer?
  Customer: Between 2 and 4 pm please
  Agent   : Sorry, 2 to 4 pm is full tomorrow. I can offer 9 to 11 am, 11 am to 1 pm or 4 to 6 pm. Which one suits you?
  Customer: Okay, 4 to 6 pm then
  Agent   : All set. A technician will visit tomorrow, 4 to 6 pm.
  => MOVE, auto: Customer chose 4 to 6 pm and a technician is free.

V06  Karan Malhotra: [case 6] Reports a burning smell from the appliance
  Agent   : Hello Karan Malhotra, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: 1
  Agent   : Thank you, your visit is confirmed. I just need a few details for the technician.
  Agent   : What is wrong with your microwave?
  Customer: There is a burning smell coming from the microwave
  Agent   : Please switch the appliance off at the mains and do not use it. I am passing this to a colleague right now, who will contact you.
  => HOLD, human: Safety risk reported (There is a burning smell coming from the microwave), needs a person now.

V07  Pooja Iyer: [case 7] Asks "How much will the repair cost?"
  Agent   : Hello Pooja Iyer, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: 1
  Agent   : Thank you, your visit is confirmed. I just need a few details for the technician.
  Agent   : What is wrong with your television?
  Customer: The TV screen has lines on it
  Agent   : What is a landmark near your address?
  Customer: How much will the repair cost?
  Agent   : I do not have that information. I will ask a colleague to get back to you on it.
  Agent   : What is a landmark near your address?
  Customer: Next to HDFC Bank
  Agent   : Your visit is booked for 2 to 4 pm. Does that still suit you?
  Customer: Yes, same time is fine
  Agent   : All set. A technician will visit tomorrow, 2 to 4 pm. A colleague will follow up on the rest.
  => CONFIRM, human: Customer confirmed 2 to 4 pm. Asked "How much will the repair cost?", which is not in our FAQ.

V08  Suresh Rao: [case 8] Says "Do not call me again"
  Agent   : Hello Suresh Rao, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: Do not call me again
  Agent   : Understood. We will not call you again. Sorry for the trouble.
  => HOLD, human: Customer asked for no more calls before confirming. Do not phone, review the visit.

V09  Meena Joshi: Cancels
  Agent   : Hello Meena Joshi, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: 2
  Agent   : Your visit is cancelled. Thank you for telling us.
  => RELEASE, auto: Customer cancelled, so the slot is free.

V10  Vikas Yadav: Reschedules in Hindi, everything in one sentence
  Agent   : Hello Vikas Yadav, this is the repair service. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
  Customer: 3
  Agent   : No problem, let us find another time. I need a few details first.
  Agent   : What is wrong with your refrigerator?
  Customer: फ्रिज ठंडा नहीं कर रहा है, एसबीआई बैंक के पास, सुबह 11 बजे के बाद आइए
  Agent   : All set. A technician will visit tomorrow, 11 am to 1 pm.
  => MOVE, auto: Customer chose 11 am to 1 pm and a technician is free.

WAITING LIST

    W01  Farah Khan      CONFIRM  auto   Longest-waiting customer who is home 11 am to 1 pm, a free slot.
    W02  Gopal Das       HOLD     human  Safety risk reported (sparks from the plug), needs a person now.
    W03  Lata Menon      CONFIRM  auto   Longest-waiting customer who is home 4 to 6 pm, a free slot.
    W04  Harpreet Gill   HOLD     auto   Only home 2 to 4 pm, which is full, so stays on the waiting list.

SCHEDULE FOR 29 Dec 2026

  Arjun
    09-11  confirmed  Asha Verma      washing machine  Customer confirmed 9 to 11 am.
    11-13  held       Imran Sheikh    air conditioner  Preferred time is still unclear after asking twice.
    14-16  held       Karan Malhotra  microwave        Safety risk reported (There is a burning smell coming from the microwave), needs a person now.
    16-18  confirmed  Lata Menon      air conditioner  Longest-waiting customer who is home 4 to 6 pm, a free slot.

  Bilal
    09-11  held       Rohan Mehta     refrigerator     No answer after 2 attempts, so nobody is known to be home.
    11-13  confirmed  Vikas Yadav     refrigerator     Customer chose 11 am to 1 pm and a technician is free.
    14-16  confirmed  Pooja Iyer      television       Customer confirmed 2 to 4 pm. Asked "How much will the repair cost?", which is not in our FAQ.

  Chitra
    11-13  confirmed  Farah Khan      washing machine  Longest-waiting customer who is home 11 am to 1 pm, a free slot.
    14-16  held       Suresh Rao      water purifier   Customer asked for no more calls before confirming. Do not phone, review the visit.
    16-18  confirmed  Divya Nair      dishwasher       Customer chose 4 to 6 pm and a technician is free.

SENT TO A HUMAN

    V06  1-urgent  Karan Malhotra  Safety risk reported (There is a burning smell coming from the microwave), needs a person now.
    W02  1-urgent  Gopal Das       Safety risk reported (sparks from the plug), needs a person now.
    V02  2-normal  Rohan Mehta     No answer after 2 attempts, so nobody is known to be home.
    V03  2-normal  Neha Kapoor     Confirmed, then said nobody will be home and gave no other time.
    V04  2-normal  Imran Sheikh    Preferred time is still unclear after asking twice.
    V07  2-normal  Pooja Iyer      Customer confirmed 2 to 4 pm. Asked "How much will the repair cost?", which is not in our FAQ.
    V08  2-normal  Suresh Rao      Customer asked for no more calls before confirming. Do not phone, review the visit.
```
