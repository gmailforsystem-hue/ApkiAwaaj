"""Sample intent examples and station database (Hindi / English / Hinglish)."""

INTENTS = {
 "BOOK_UNRESERVED_TICKET": [
  "Mujhe Lucknow jana hai.", "I want to travel to Lucknow.", "Lucknow ka ticket chahiye.",
  "Lucknow ke liye ticket book karo.", "मुझे लखनऊ जाना है।", "लखनऊ का टिकट चाहिए।",
  "I need a general ticket to Kanpur.", "Delhi se Agra ka unreserved ticket do.",
  "Book a ticket from Delhi to Jaipur.", "मुझे दिल्ली से आगरा का सामान्य टिकट चाहिए।",
  "Ek ticket Varanasi ke liye banao.", "Mujhe Patna ka ticket lena hai."],
 "BOOK_PLATFORM_TICKET": [
  "Mujhe platform ticket chahiye.", "I need a platform ticket.", "Platform ticket book karo.",
  "प्लेटफॉर्म टिकट चाहिए।", "Two platform tickets for Kanpur station.", "Station par jaane ke liye platform ticket do.",
  "मुझे प्लेटफार्म टिकट लेना है।", "Ek platform ticket dena."],
 "CHANGE_SOURCE": [
  "Source badal do.", "Change the starting station.", "Main Delhi se nahi, Kanpur se jaunga.",
  "Departure station change karo.", "यात्रा की शुरुआत का स्टेशन बदल दो।", "Start from Kanpur instead.",
  "Kanpur se chalna hai.", "Boarding station Agra karo."],
 "CHANGE_DESTINATION": [
  "Destination badal do.", "Change the destination.", "Lucknow nahi, Varanasi jana hai.",
  "Actually I want to go to Patna.", "मंज़िल बदल दो।", "Lucknow ki jagah Kanpur kar do.",
  "Make the destination Agra.", "Nahi, Jaipur ka ticket chahiye."],
 "CHANGE_PASSENGER_COUNT": [
  "Do log hain.", "Two passengers.", "Teen ticket chahiye.", "यात्रियों की संख्या चार कर दो।",
  "Passenger count change karo.", "We are three people.", "Paanch yatri hain.", "Make it 2 tickets."],
 "CHANGE_TICKET_TYPE": [
  "Unreserved nahi, platform ticket do.", "Change ticket type.", "Switch to a platform ticket.",
  "टिकट का प्रकार बदल दो।", "Platform nahi, general ticket chahiye.", "Make it an unreserved ticket instead.",
  "Ticket type badal do."],
 "CONFIRM_BOOKING": [
  "Haan, confirm karo.", "Yes, confirm it.", "Ji haan, theek hai.", "हाँ, बुक कर दो।",
  "Sahi hai, aage badho.", "That is correct, go ahead.", "Haan", "Yes please proceed.", "ठीक है, कन्फर्म करो।"],
 "REJECT_BOOKING": [
  "Nahi, ye sahi nahi hai.", "No, that is wrong.", "Galat hai.", "नहीं, यह सही नहीं है।",
  "Nahi, dobara batata hoon.", "No don't confirm.", "Ruko, galat details hain."],
 "CANCEL_BOOKING": [
  "Booking cancel karo.", "Cancel my booking.", "Mujhe ticket nahi chahiye.", "बुकिंग रद्द कर दो।",
  "Rehne do, cancel.", "Forget it, cancel everything.", "Cancel kar do."],
 "PAUSE_CONVERSATION": [
  "Ek minute ruko.", "Wait a moment.", "Thodi der ruko.", "एक मिनट रुकिए।", "Hold on please.", "Pause karo."],
 "REPEAT_RESPONSE": [
  "Dobara bolo.", "Please repeat that.", "Phir se batao.", "फिर से बोलिए।", "Say that again.", "Kya kaha? Repeat karo."],
 "RESTART_BOOKING": [
  "Shuru se start karo.", "Start over.", "Naye sire se booking karo.", "फिर से शुरू करो।",
  "Let's begin again from scratch.", "Restart booking."],
 "ASK_FARE": [
  "Kitna kiraya lagega?", "How much is the fare?", "Ticket ka price kya hai?", "किराया कितना है?",
  "What will it cost?", "Ticket kitne ka hai?"],
 "ASK_STATUS": [
  "Meri booking ka status batao.", "What is the status of my booking?", "Abhi tak kya details li hain?",
  "मेरी बुकिंग की स्थिति बताओ।", "What have you noted so far?", "Booking kahan tak pahunchi?"],
}
BOOKING_INTENTS = {"BOOK_UNRESERVED_TICKET", "BOOK_PLATFORM_TICKET"}

def _s(code, name, hi, city, aliases, lat, lon):
    return dict(code=code, name=name, hi=hi, city=city, aliases=aliases, lat=lat, lon=lon)

STATIONS = [
 _s("NDLS", "New Delhi", "नई दिल्ली", "Delhi", ["delhi", "dilli", "दिल्ली", "new delhi", "nai dilli", "ndls", "delhi station"], 28.643, 77.219),
 _s("DLI", "Delhi Junction (Old Delhi)", "दिल्ली जंक्शन", "Delhi", ["delhi", "dilli", "दिल्ली", "old delhi", "purani dilli", "delhi junction", "delhi jn", "dli"], 28.661, 77.228),
 _s("NZM", "Hazrat Nizamuddin", "हज़रत निज़ामुद्दीन", "Delhi", ["delhi", "dilli", "दिल्ली", "nizamuddin", "nizamuddin station", "nzm", "निज़ामुद्दीन"], 28.589, 77.254),
 _s("LKO", "Lucknow Charbagh", "लखनऊ चारबाग", "Lucknow", ["lucknow", "lakhnau", "laknau", "luknow", "लखनऊ", "lucknow charbagh", "charbagh", "चारबाग", "lko"], 26.832, 80.923),
 _s("LJN", "Lucknow Junction", "लखनऊ जंक्शन", "Lucknow", ["lucknow", "lakhnau", "laknau", "luknow", "लखनऊ", "lucknow junction", "lucknow jn", "लखनऊ जंक्शन", "ljn"], 26.838, 80.930),
 _s("CNB", "Kanpur Central", "कानपुर सेंट्रल", "Kanpur", ["kanpur", "kaanpur", "cawnpore", "कानपुर", "kanpur central", "cnb"], 26.454, 80.351),
 _s("AGC", "Agra Cantt", "आगरा कैंट", "Agra", ["agra", "aagra", "आगरा", "agra cantt", "agra cant", "agc"], 27.158, 77.990),
 _s("JP", "Jaipur Junction", "जयपुर जंक्शन", "Jaipur", ["jaipur", "jaypur", "जयपुर", "jaipur junction", "jp"], 26.920, 75.787),
 _s("BSB", "Varanasi Junction", "वाराणसी जंक्शन", "Varanasi", ["varanasi", "banaras", "benares", "kashi", "वाराणसी", "बनारस", "varanasi junction", "bsb"], 25.328, 82.987),
 _s("PNBE", "Patna Junction", "पटना जंक्शन", "Patna", ["patna", "patana", "पटना", "patna junction", "pnbe"], 25.602, 85.138),
 _s("PRYJ", "Prayagraj Junction", "प्रयागराज जंक्शन", "Prayagraj", ["prayagraj", "allahabad", "illahabad", "प्रयागराज", "इलाहाबाद", "pryj"], 25.446, 81.827),
]
