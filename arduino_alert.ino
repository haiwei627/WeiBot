// Safe demo: built-in LED flashes on an alert. No striking mechanism.
unsigned long until = 0;
bool active = false;
void setup() { Serial.begin(9600); pinMode(LED_BUILTIN, OUTPUT); }
void loop() {
  while (Serial.available()) {
    if (Serial.read() == 'A') { active = true; until = millis() + 700; digitalWrite(LED_BUILTIN, HIGH); }
  }
  if (active && (long)(millis() - until) >= 0) { digitalWrite(LED_BUILTIN, LOW); active = false; }
}
