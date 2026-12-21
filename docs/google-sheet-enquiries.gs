/**
 * Nuvont Capital: Contact page enquiries -> Google Sheet
 *
 * Paste this whole file into Extensions > Apps Script of the Google Sheet that should
 * receive the enquiries, then Deploy > New deployment > Web app
 * (Execute as: Me, Who has access: Anyone). Step by step: docs/CONTACT-FORM-SETUP.md
 *
 * What it does
 *  - doPost: takes one enquiry from the website form and adds one row to the "Enquiries" tab.
 *  - It never reads anything back to the website and never sends an email.
 *  - A cell that starts with = + - or @ is saved with a leading apostrophe, so it can never run as a formula
 *    (a formula in a public form could read other rows of this Sheet).
 *  - A hidden "hp_extra" field is for robots: if it has text, nothing is saved.
 *  - Name and message are required. Every field has a length limit.
 *  - At most 30 enquiries a minute are accepted, so one robot cannot fill the Sheet.
 */

var TAB_NAME = "Enquiries";
var HEADERS = ["Received (IST)", "Name", "Number", "Company or individual investor", "Message"];
var MAX_LENGTH = { "Name": 120, "Number": 40, "Company or individual investor": 120, "Message": 3000 };
var MAX_PER_MINUTE = 30;

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    lock.waitLock(15000);
    var p = (e && e.parameter) || {};

    // Robots fill the hidden field. Pretend it worked, save nothing.
    if (p["hp_extra"]) { return reply_("ok"); }

    var name = clean_(p["Name"], MAX_LENGTH["Name"]);
    var message = clean_(p["Message"], MAX_LENGTH["Message"]);
    if (!name || !message) { return reply_("invalid"); }

    var cache = CacheService.getScriptCache();
    var recent = Number(cache.get("recent") || 0);
    if (recent >= MAX_PER_MINUTE) { return reply_("busy"); }
    cache.put("recent", String(recent + 1), 60);

    var row = [
      Utilities.formatDate(new Date(), "Asia/Kolkata", "dd MMM yyyy HH:mm:ss"),
      noFormula_(name),
      noFormula_(clean_(p["Number"], MAX_LENGTH["Number"])),
      noFormula_(clean_(p["Company or individual investor"], MAX_LENGTH["Company or individual investor"])),
      noFormula_(message)
    ];

    var sheet = tab_();
    var range = sheet.getRange(sheet.getLastRow() + 1, 1, 1, row.length);
    range.setNumberFormat("@");        // plain text, so nothing is turned into a number or a date
    range.setValues([row]);
    return reply_("ok");
  } catch (err) {
    return reply_("error");
  } finally {
    try { lock.releaseLock(); } catch (ignore) {}
  }
}

// Opening the web app address in a browser only shows that it is running. It shows no enquiries.
function doGet() { return reply_("Nuvont Capital enquiry form is running."); }

function clean_(value, max) {
  var text = String(value == null ? "" : value)
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, "")   // control characters
    .trim();
  return text.length > max ? text.substring(0, max) : text;
}

// Google Sheets runs any text that starts with = as a formula, even in a plain-text cell. A leading
// apostrophe makes it ordinary text. The same is done for + - @ because Excel and Sheets treat those as formula starters too.
function noFormula_(text) {
  return /^[=+\-@]/.test(text) ? "'" + text : text;
}

function tab_() {
  var book = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = book.getSheetByName(TAB_NAME);
  if (!sheet) {
    sheet = book.insertSheet(TAB_NAME);
    sheet.getRange(1, 1, 1, HEADERS.length).setNumberFormat("@").setValues([HEADERS]).setFontWeight("bold");
    sheet.setFrozenRows(1);
    sheet.setColumnWidth(5, 520);
  }
  return sheet;
}

function reply_(text) {
  return ContentService.createTextOutput(text);
}
