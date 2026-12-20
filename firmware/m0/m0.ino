// NÜDO M0 — firmware del único ESP32 de la máquina.
// Lee la báscula (HX711) y el sensor de metal (por optoacoplador), maneja el alimentador y la luz blanca,
// y manda una línea JSON por evento por USB (115200). Formato: schema/eventos.md
//
// Comandos por USB (una línea cada uno):
//   open L-0007 500     abre el lote con meta de 500 g y prende el alimentador
//   close               cierra el lote y apaga el alimentador
//   tare                pone la báscula en cero
//   cal 200             calibra con un peso conocido de 200 g ya puesto en la báscula
//   light blink|on|off  luz blanca alternando cada 250 ms, fija o apagada
//   feeder on|off       alimentador a mano (pruebas)
//
// Librería: "HX711" de Bogdan Necula (Arduino Library Manager o PlatformIO).
//
// Arranca aunque el HX711 no esté conectado: avisa {"event":"no_scale"} y no usa la meta de gramos.
// El factor de calibración (cal) se guarda en memoria (Preferences) y se recupera al reiniciar.

#include <Arduino.h>
#include <HX711.h>
#include <Preferences.h>

const int PIN_HX_DT = 16, PIN_HX_SCK = 17;
const int PIN_METAL = 27;    // salida del optoacoplador
const int PIN_FEEDER = 26;   // MOSFET A: motor de la tolva
const int PIN_LIGHT = 25;    // MOSFET B: tira blanca
const bool METAL_ACTIVE_LOW = true;  // cambia a false si el optoacoplador da HIGH al detectar metal
const unsigned long LIGHT_MS = 250, SCALE_MS = 200, METAL_DEBOUNCE_MS = 20;

HX711 scale;
Preferences prefs;
float calFactor = 420.0f;  // POR_CALIBRAR con "cal <gramos>"; se guarda con Preferences
float grams = 0;
bool scaleReady = false;   // ¿responde el HX711? el firmware arranca igual aunque no esté
String lot = "-";
float target = 500;
bool feeding = false, blinkMode = false, lightOn = false;
unsigned long tLight = 0, tScale = 0, tMetalChange = 0;
bool metalStable = false, metalRaw = false;

void emit(const char* src, const String& body) {
  Serial.printf("{\"t\":%lu,\"src\":\"%s\",\"lot\":\"%s\"%s%s}\n", millis(), src, lot.c_str(),
                body.length() ? "," : "", body.c_str());
}

void setFeeder(bool on) { feeding = on; digitalWrite(PIN_FEEDER, on ? HIGH : LOW); }
void setLight(bool on) {
  lightOn = on;
  digitalWrite(PIN_LIGHT, on ? HIGH : LOW);
  emit("light", String("\"on\":") + (on ? "true" : "false"));
}

// El HX711 puede no estar conectado (se desarrolla sin la báscula). Espera a que responda con
// timeout; si no, avisa una vez con no_scale y deja scaleReady en false.
bool scaleResponds() {
  scaleReady = scale.wait_ready_timeout(1000);
  if (!scaleReady) emit("system", "\"event\":\"no_scale\"");
  return scaleReady;
}

void handle(String line) {
  line.trim();
  if (line.startsWith("open")) {
    int a = line.indexOf(' '), b = line.indexOf(' ', a + 1);
    lot = b > 0 ? line.substring(a + 1, b) : line.substring(a + 1);
    if (b > 0) target = line.substring(b + 1).toFloat();
    emit("system", String("\"event\":\"lot_open\",\"target_g\":") + String(target, 1));
    setFeeder(true);
  } else if (line == "close") {
    setFeeder(false);
    emit("system", "\"event\":\"lot_close\"");
  } else if (line == "tare") {
    if (scaleResponds()) { scale.tare(10); emit("system", "\"event\":\"tare\""); }
  } else if (line.startsWith("cal")) {
    if (scaleResponds()) {
      float known = line.substring(4).toFloat();
      long raw = scale.get_value(10);
      if (known > 0 && raw != 0) {
        calFactor = raw / known;
        scale.set_scale(calFactor);
        prefs.putFloat("calFactor", calFactor);  // se conserva al reiniciar
      }
      emit("system", String("\"event\":\"cal\",\"factor\":") + String(calFactor, 3));
    }
  } else if (line.startsWith("light")) {
    String m = line.substring(6);
    blinkMode = (m == "blink");
    if (!blinkMode) setLight(m == "on");
  } else if (line.startsWith("feeder")) {
    setFeeder(line.endsWith("on"));
    emit("system", String("\"event\":\"feeder_") + (feeding ? "on" : "off") + "\",\"reason\":\"manual\"");
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_FEEDER, OUTPUT); pinMode(PIN_LIGHT, OUTPUT);
  pinMode(PIN_METAL, INPUT_PULLUP);
  setFeeder(false); digitalWrite(PIN_LIGHT, LOW);

  prefs.begin("nudo", false);
  calFactor = prefs.getFloat("calFactor", calFactor);  // último valor calibrado, o el default

  scale.begin(PIN_HX_DT, PIN_HX_SCK);
  pinMode(PIN_HX_DT, INPUT_PULLUP);   // DT en alto: arranca aunque no esté el HX711
  scale.set_scale(calFactor);
  emit("system", String("\"event\":\"boot\",\"fw\":\"m0-0.2\",\"cal\":") + String(calFactor, 3));
  if (scaleResponds()) scale.tare(10);
}

void loop() {
  static String buf;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') { handle(buf); buf = ""; } else if (c != '\r') buf += c;
  }
  unsigned long now = millis();

  if (blinkMode && now - tLight >= LIGHT_MS) { tLight = now; setLight(!lightOn); }

  // Báscula: una lectura cuando el HX711 está listo, promedio móvil para no bloquear la luz.
  if (scaleReady && scale.is_ready()) grams = 0.7f * grams + 0.3f * scale.get_units(1);
  if (now - tScale >= SCALE_MS) {
    tScale = now;
    emit("scale", String("\"g\":") + String(grams, 1));
    if (scaleReady && feeding && grams >= target) {  // sin báscula no se usa la meta de gramos
      setFeeder(false);
      emit("system", "\"event\":\"feeder_off\",\"reason\":\"target_reached\"");
    }
  }

  // Metal: con antirrebote; avisa solo cuando aparece.
  bool raw = digitalRead(PIN_METAL) == (METAL_ACTIVE_LOW ? LOW : HIGH);
  if (raw != metalRaw) { metalRaw = raw; tMetalChange = now; }
  if (now - tMetalChange >= METAL_DEBOUNCE_MS && metalStable != metalRaw) {
    metalStable = metalRaw;
    if (metalStable) emit("inductive", "\"metal\":true");
  }
}
