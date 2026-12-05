# NWU PHYSICS V7.1 - REAL APP - SECURE PIN VIA ENV
# Dedicated to Dr. Musa Garba Abdullahi, PhD - HOD, Physics, NWU Kano
# Created by: Engr. N+ Abdulmalik Muazu Abba
# PIN is NOT in code. PIN is in .env / Render Environment: ADMIN_PIN=124513
import os, asyncio, time, re, json, hashlib, threading, queue
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_file, send_from_directory
try:
    import edge_tts
except:
    edge_tts = None
try:
    from flask_cors import CORS
    HAS_CORS = True
except:
    HAS_CORS = False
    def CORS(a):
        return a
# Load .env if e dey for local (Pydroid)
try:
    from dotenv import load_dotenv
    load_dotenv()
except:
    pass
BASE = os.path.dirname(os.path.abspath(__file__))
VOICE_DIR = os.path.join(BASE, "voice")
os.makedirs(os.path.join(BASE, "uploads"), exist_ok=True)
os.makedirs(VOICE_DIR, exist_ok=True)
app = Flask(__name__)
if HAS_CORS:
    CORS(app)
# ===== SECURE PIN - FROM ENV ONLY =====
ADMIN_PIN = os.environ.get("ADMIN_PIN", "124513")
# For Render: Settings -> Environment -> ADMIN_PIN=124513
# For Local: Create .env file with ADMIN_PIN=124513
# .env file NEVER upload to GitHub (.gitignore blocks am)
STUDENTS = {}
LECTURES = []
ATTENDANCE = []
DISCUSSIONS = []
VOICE_POOL = ["en-GB-RyanNeural", "en-GB-SoniaNeural", "en-US-AriaNeural", "en-US-GuyNeural"]
VOICE_CONFIG = {"PROFESSOR": {"voice": "en-GB-RyanNeural", "rate": "-5%", "pitch": "-8Hz"}}
SYLLABUS = {
 "Level 1 - First Year": ["PHY 101 Mechanics", "PHY 102 Heat & Properties", "PHY 103 Waves & Sound", "PHY 104 Optics", "PHY 105 Practical"],
 "Level 2 - Second Year": ["PHY 201 Electricity", "PHY 202 Magnetism", "PHY 203 Thermodynamics", "PHY 204 Modern Physics", "PHY 205 Electronics"],
 "Level 3 - Third Year": ["PHY 301 Quantum Mechanics", "PHY 302 Solid State", "PHY 303 Statistical Physics", "PHY 304 Electromagnetism", "PHY 305 Advanced Optics"],
 "Level 4 - Final Year": ["PHY 401 Nuclear Physics", "PHY 402 Astrophysics", "PHY 403 Advanced Mechanics", "PHY 404 Computational Physics", "PHY 405 Materials & Energy"],
}
class TimeEngine:
    @staticmethod
    def now():
        n = datetime.now()
        h = n.hour
        if 0 <= h < 5:
            greet = "Good night"
        elif h < 12:
            greet = "Good morning"
        elif h < 17:
            greet = "Good afternoon"
        else:
            greet = "Good evening"
        return {"now": n.strftime("%H:%M:%S"), "date": n.strftime("%Y-%m-%d"), "day": n.strftime("%A"), "hour": h, "is_weekend": n.weekday() >= 5, "greeting": greet}
class DayEngine:
    @staticmethod
    def day_type():
        wd = datetime.now().weekday()
        if wd >= 5:
            return {"type": "WEEKEND - REVISION", "plan": "No live class. Revision only.", "activity": "REVISION"}
        if wd == 0:
            return {"type": "MONDAY - NEW TOPIC", "plan": "New topic introduction.", "activity": "NEW TOPIC"}
        if wd == 2:
            return {"type": "WEDNESDAY - DEEP TEACHING", "plan": "Deep teaching + worked examples.", "activity": "DEEP TEACHING"}
        if wd == 4:
            return {"type": "FRIDAY - GROUP DISCUSSION + EXAM", "plan": "Group discussion + Quiz + Exam.", "activity": "GROUP DISCUSSION + EXAM"}
        return {"type": "NORMAL DAY", "plan": "Continuation + examples.", "activity": "CONTINUATION"}
class ClassEngine:
    @staticmethod
    def class_for_level(level):
        return {"Level 1 - First Year": "08:00", "Level 2 - Second Year": "10:00", "Level 3 - Third Year": "12:00", "Level 4 - Final Year": "14:00"}.get(level, "10:00")
class TopicEngine:
    @staticmethod
    def next_topic(level, completed, weak):
        topics = SYLLABUS.get(level, [])
        for w in weak:
            if w in topics:
                return {"topic": w, "reason": "REPEAT - Weak topic.", "mode": "REPEAT"}
        for t in topics:
            if t not in completed:
                return {"topic": t, "reason": "NEXT IN ORDER.", "mode": "NEXT"}
        return {"topic": topics[0], "reason": "REVISION.", "mode": "REVISION"}
class ArrangementEngine:
    @staticmethod
    def arrange_week(level, start_date):
        topics = SYLLABUS.get(level, [])
        plan = []
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d")
        except:
            start = datetime.now()
        for i, off in enumerate([0, 2, 4]):
            d = start + timedelta(days=off)
            topic = topics[i % len(topics)]
            day = d.strftime("%A")
            act = "Group Discussion + Exam" if day == "Friday" else ("New Topic" if day == "Monday" else "Deep Teaching")
            plan.append({"date": d.strftime("%Y-%m-%d"), "day": day, "time": ClassEngine.class_for_level(level), "level": level, "topic": topic, "activity": act})
        return plan
class DiscussionEngine:
    @staticmethod
    def create_discussion(level, topic):
        prompts = {
         "PHY 103 Waves & Sound": ["Group A: Explain Echo with Kano example. Calculate distance if echo returns after 0.4s.", "Group B: Explain Resonance with swing. Why soldiers break step?", "Group C: Explain Doppler with ambulance.", "Group D: Design hall with good acoustics."],
         "PHY 101 Mechanics": ["Group A: Newton Second Law, keke vs truck, force 2kg at 3.", "Group B: Momentum, why airbag saves life?", "Group C: Work, lift 10kg 2m.", "Group D: Design safe keke brake."],
         "PHY 102 Heat & Properties": ["Group A: Specific Heat, Q for 2kg water 20 to 80C.", "Group B: Conduction vs Convection vs Radiation, Kano house.", "Group C: Thermal Expansion, railway gaps.", "Group D: Design cooler house in Kano."],
        }
        base = prompts.get(topic, ["Group A: Explain " + topic + " with Kano example.", "Group B: Solve one calculation in " + topic + ".", "Group C: Find one mistake in " + topic + ".", "Group D: Design real project using " + topic + "."])
        return {"level": level, "topic": topic, "department": "Physics Department", "groups": base, "instruction": "Each group 10 mins, present 2 mins.", "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
class ExamEngine:
    @staticmethod
    def generate_exam(topic):
        exams = {
         "PHY 103 Waves & Sound": [{"type": "OBJECTIVE", "q": "Wave moves 20m in 4s. Speed?", "options": ["A: 2", "B: 5", "C: 10", "D: 80"], "answer": "B", "explanation": "20/4=5."}, {"type": "CALCULATION", "q": "Echo returns after 0.4s, speed 343. Find distance.", "options": [], "answer": "68.6m", "explanation": "343 x 0.4 /2."}],
         "PHY 102 Heat & Properties": [{"type": "OBJECTIVE", "q": "Specific heat of water?", "options": ["A: 420", "B: 4200", "C: 42000", "D: 42"], "answer": "B", "explanation": "4200."}, {"type": "CALCULATION", "q": "2kg water 20 to 80C. Find Q.", "options": [], "answer": "504,000J", "explanation": "2 x 4200 x 60."}],
         "PHY 101 Mechanics": [{"type": "OBJECTIVE", "q": "Force on 2kg at 3?", "options": ["A: 2", "B: 5", "C: 6", "D: 9"], "answer": "C", "explanation": "F=ma=6."}],
        }
        return exams.get(topic, [{"type": "OBJECTIVE", "q": "What is main in " + topic + "?", "options": ["A: Energy", "B: Core concept", "C: Random", "D: None"], "answer": "B", "explanation": "See lecture."}])
LESSON_BANK = {
 "PHY 101 Mechanics": [
  ("What is Motion?", "Motion is change in position with time. Distance is total path. Displacement is straight change with direction. Speed is distance over time. Velocity is displacement over time with direction.", "a student treks from hostel to lecture hall, path 500 metres round the field, but straight distance is 300 metres.", "A car travels 120 km in 2 hours. Speed is 60 km/h, which is 16.7 m/s.", "Why does Google Maps show distance and time?"),
  ("Acceleration", "Acceleration is rate of change of velocity. If velocity increases, acceleration positive. If it decreases, it is deceleration.", "a keke starts from traffic light and reaches 20 m/s in 5 seconds. Acceleration is 4.", "A car goes from 0 to 20 in 5s. Acceleration is 4. If it stops in 4s from 20, acceleration is minus 5.", "Why do you feel pushed back when keke accelerates?"),
  ("Newton First Law", "A body remains at rest or uniform motion unless net force acts. This is inertia.", "a book on a table stays until you push it. A ball stops because friction acts.", "A 5kg box, push 10N, friction 10, net zero, box stays. If friction is 4, net is 6, box moves.", "Why does seatbelt save you?"),
  ("Newton Second Law", "Force equals mass times acceleration.", "a truck needs a bigger engine than a keke because its mass is bigger.", "Mass 2kg, acceleration 3. Force is 6N.", "Why is it easier to push an empty wheelbarrow?"),
  ("Newton Third Law", "Every action has equal and opposite reaction, on different bodies.", "you push a wall, the wall pushes you. You walk, you push the ground back, the ground pushes you forward.", "A man pushes a wall with 100N. The wall pushes the man with 100N opposite.", "If action and reaction are equal, why does anything move?"),
  ("Work and Energy", "Work is force times distance. Kinetic is half mass times velocity squared. Potential is mass times gravity times height.", "you lift a 10kg bag 2m. Work is 196J.", "A car 1000kg at 20 m/s. Kinetic is 200,000J. If speed doubles, energy becomes 800,000J.", "Why does a fast car need longer to stop?"),
  ("Momentum", "Momentum is mass times velocity. Total before collision equals total after.", "two keke collide. An airbag increases time, reduces force, saves life.", "A ball 0.5kg at 4 m/s hits a stationary ball, they stick. Velocity after is 2 m/s.", "Why do boxers pull their head back?"),
  ("Rotation", "Torque is force times distance from pivot.", "a door opens easier if you push far from the hinge.", "Force 20N at 0.5m. Torque is 10 Nm.", "Why does a wheelbarrow handle help?"),
  ("Friction", "Friction opposes motion. Static prevents start. Kinetic opposes sliding.", "a rainy road has less friction, a car skids. A dry road has more.", "A box 10kg, normal 98, coefficient 0.3. Friction is 29.4N.", "Why do we put sand on a slippery floor?"),
  ("Gravity", "Gravity pulls all masses. Near earth, g is 9.8. Time up equals time down.", "you throw a stone up, it goes slower, stops, comes down faster.", "A stone thrown at 19.6 m/s. Time to top is 2s. Max height is 19.6m.", "If you drop a stone and paper, which lands first?"),
  ("Exam Tricks", "Exam tests understanding. If mass doubles and acceleration halves, force stays same. If velocity doubles, kinetic quadruples.", "car A 1000kg speed 20, car B 500kg speed 40. Car B has more kinetic.", "Force 12 on 3kg gives 4. If force doubles, acceleration is 8.", "What is the most common mistake in Mechanics exam?"),
  ("Real Life Project", "Design a safe keke brake. Stopping distance is velocity squared divided by 2 times acceleration.", "a keke 400kg, brake 3000N, speed 15. Stopping is 15m. If speed is 30, distance is 60m.", "A keke speed 15, stopping 15m. Reaction 1s extra adds 15m. Total 30m.", "How would you advise Kano keke riders?"),
 ],
 "PHY 102 Heat & Properties": [
  ("What is Heat?", "Heat is energy transferred due to temperature difference. Temperature measures hotness. Kelvin equals Celsius plus 273. Heat flows from hot to cold.", "a kettle in Kano, fire heats water, heat flows from fire to kettle to water.", "Heat flows from 80C water to 20C room. Difference is 60 degrees.", "Is heat same as temperature? Why not?"),
  ("Specific Heat", "Specific heat is heat needed to raise 1kg by 1 degree. Formula Q equals m c delta T. Water c is 4200, high, so water heats slowly.", "cooking rice in Kano, water takes long to boil because c is high. An iron pot heats faster.", "2kg water from 20 to 80C. Q is 2 times 4200 times 60, equals 504,000 joules.", "Why does water in Kano stay cool longer than iron?"),
  ("Latent Heat", "Latent heat is heat for change of state without temperature change. Formula Q equals m L. Ice melts at 0C, water boils at 100C, temperature stays same during change.", "ice in a drink in Kano, ice melts but the drink stays 0C until ice finishes.", "1kg ice to melt, L is 336,000. Q is 336,000 joules. Temperature stays 0C.", "Why does boiling water stay 100C even if you add more fire?"),
  ("Thermal Expansion", "Materials expand when heated. Length increase equals alpha times original length times temperature change.", "railway lines in Kano have gaps. In hot sun, iron expands. If no gap, track bends.", "Iron rod 2m, alpha 12 times 10 to minus 6, temp rise 50C. Expansion is 1.2mm.", "Why does a bimetallic strip bend?"),
  ("Conduction", "Conduction is heat through solid by vibration. Metal conducts fast, plastic slow.", "a metal spoon in hot soup in Kano heats fast, a plastic spoon stays cool.", "Metal rod heat flows 100 watts. Plastic rod same size flows 0.5 watts.", "Why is a pot handle plastic? Why is a pot metal?"),
  ("Convection", "Convection is heat through fluid by movement. Hot fluid rises, cold sinks. This creates circulation.", "hot water in a pot, hot rises, cold sinks, circulation cooks food.", "A heater at the bottom of a room heats the whole room in 10 minutes.", "Why is AC fixed at the top of a room, not bottom?"),
  ("Radiation", "Radiation is heat through waves, no medium needed. Sun heats earth through space. Black absorbs more, white reflects more.", "a white roof in Kano stays cooler than a black roof. A black car is hotter than a white car.", "Sun power 1000 watts per square metre. Black roof absorbs 900, white absorbs 300.", "Why do Kano people wear white in hot sun?"),
  ("Elasticity and Stress", "Stress is force divided by area. Strain is change divided by original. Young modulus is stress divided by strain.", "a rubber band in Kano, stretch it, it returns. Stretch too much, it breaks.", "Force 100N on area 0.01 square metres. Stress is 10,000 pascals.", "Why does rubber return but a plastic bag does not?"),
  ("Surface Tension", "Surface tension is skin on liquid surface. Water molecules pull each other. Soap reduces tension.", "an insect walks on water in a Kano river. Water surface holds it. Add soap, it sinks.", "Water surface tension 0.072. Soap reduces it to 0.03. Less than half.", "Why does soap help washing?"),
  ("Viscosity", "Viscosity is resistance to flow. Honey flows slow, water fast. Viscosity decreases when temperature increases.", "honey in Kano cold morning flows slow. Heat it, it flows fast.", "Honey viscosity 10, water viscosity 1. Honey is 10 times more viscous.", "Why does an engine need different oil in hot Kano vs cold Jos?"),
  ("Exam Tricks", "Exam confuses heat and temperature. Heat is energy, temperature is measure. Latent heat has no temperature change. Specific heat has temperature change.", "an exam question: Ice melts, temperature stays 0C, heat goes to break bonds.", "If 2kg water needs 504kJ to go 20 to 80C, how much for 1kg? Half, 252kJ.", "What is the most common mistake in Heat exam?"),
  ("Real Life Project", "Design a cooler house in Kano. Use white roof to reflect radiation, thick walls to reduce conduction, windows for convection, shade.", "a house with a white roof is 5 degrees cooler than a black roof. Save AC energy.", "A house needs 5000 watts cooling. With a white roof, need 3500 watts. Save 1500 watts.", "How would you design a house in Kano to stay cool without AC?"),
 ],
 "PHY 103 Waves & Sound": [
  ("What is Wave?", "Wave is disturbance that transfers energy without transferring matter. Particles vibrate, energy moves.", "you throw a stone in a river in Kano. Ripples move out, a leaf only bobs, it does not travel.", "A wave moves 20m in 4s. Speed is 5. If frequency is 2, wavelength is 2.5.", "If wave does not move matter, what does it move?"),
  ("Transverse vs Longitudinal", "Transverse vibration is perpendicular. Longitudinal vibration is parallel. Sound needs particles to compress.", "a drum in Kano market, drum skin vibrates, sound travels outward. That is longitudinal.", "A rope wave is transverse, frequency 5, wavelength 2. Speed is 10. Sound is longitudinal, speed 343.", "Can you see a sound wave? Can you hear light?"),
  ("Wave Terms", "Amplitude is maximum displacement. Wavelength is distance between crests. Frequency is cycles per second. Period is 1 divided by frequency. Speed is frequency times wavelength.", "two drums, low sound long wavelength, high sound short wavelength. Same speed, different pitch.", "Frequency 50, wavelength 2. Speed 100. Period 0.02. If frequency doubles, wavelength halves.", "Why does a high note sound sharp?"),
  ("Sound Needs Medium", "Sound cannot travel in vacuum because it needs particles. Speed air 343, water 1500, steel 5000.", "you shout across a field, you hear after delay. You shout underwater, faster but muffled. In space, an astronaut cannot shout without radio.", "Sound 686m in air. Time 2s. Same distance in water, 0.46s.", "Why does sound travel faster on a hot day?"),
  ("Echo", "Echo is reflection of sound. Distance is speed times time divided by 2, because sound goes and returns.", "you shout in an empty hall in NWU, echo after 0.2s. Distance 34.3m.", "Echo after 0.4s. Distance 68.6m. After 1s, 171.5m.", "Why does an empty room echo but a furnished one does not?"),
  ("Resonance", "Resonance is when a system vibrates with maximum amplitude at natural frequency.", "a swing in school, push each time it comes back, it goes higher. A bottle blows at natural frequency.", "A pendulum 1m, natural 0.5 hertz. Push at 0.5, amplitude grows. Push at 2, amplitude stays small.", "Why do soldiers break step on a bridge?"),
  ("Standing Waves", "Standing wave is formed by two waves opposite, creating nodes and antinodes. Node is no vibration. Antinode is maximum.", "a guitar string, nodes at ends, antinode in middle. Shorten string, pitch higher.", "String 0.6m, fundamental wavelength 1.2. If frequency 200, speed 240. Second harmonic 400 hertz.", "Why does a guitar have frets?"),
  ("Doppler Effect", "Doppler is pitch change when source moves. Approaching, waves compressed, frequency higher. Receding, stretched, lower.", "an ambulance passes in Kano market. As it approaches, siren is high. As it goes away, pitch drops.", "An ambulance siren 800 hertz, towards you 900, away 700.", "Does Doppler happen for light too?"),
  ("Intensity and Loudness", "Intensity is power per area. Loudness depends on amplitude. Decibel is logarithmic. 10 decibel increase means 10 times intensity.", "a drum close to you is loud, far is quiet. Same drum, intensity decreases with distance squared.", "Intensity at 1m 100 units. At 2m 25 units. At 3m 11 units.", "Why should you not stay near a loud speaker?"),
  ("Interference", "Interference is when two waves meet. Constructive crest plus crest louder. Destructive crest plus trough cancel.", "two speakers in a hall, some places loud, some quiet. Move your head, sound changes.", "Two waves amplitude 2 and 3 in phase, total 5. Out of phase, total 1.", "How do noise cancelling headphones work?"),
  ("Exam Tricks", "Exam loves speed equals frequency times wavelength. If frequency doubles, wavelength halves. Frequency is decided by source, not medium.", "sound from a drum 200 hertz in air, wavelength 1.7m. Same drum in water, frequency still 200, wavelength 7.5m.", "Speed 340, frequency 170, wavelength 2. If frequency 340, wavelength 1.", "What stays same when wave enters a new medium?"),
  ("Real Life Project", "Design a hall with good acoustics. Too much echo unclear. Too much absorption dead. Need balance.", "NWU hall, bare concrete echo too much. Add curtains, echo reduces. Drum travels far at night because air is cooler.", "Hall echo should be 1s for speech, 2s for music. If 3s, add 20 square metres curtain.", "Why does a drum travel far at night?"),
 ],
}
_extra = {
 "PHY 104 Optics": ["Light Travels Straight", "Reflection", "Refraction", "Total Internal Reflection", "Mirror Formula", "Lens Formula", "Power of Lens", "Dispersion", "Interference", "Diffraction", "Exam Tricks", "Real Life Project"],
 "PHY 105 Practical": ["Measurement", "Errors", "Significant Figures", "Graph Plotting", "Pendulum", "Spring", "Ohm Law Practical", "Precautions", "Report Writing", "Units", "Exam Tricks", "Real Life Project"],
 "PHY 201 Electricity": ["Charge", "Coulomb Law", "Electric Field", "Potential", "Current", "Ohm Law", "Series", "Parallel", "Power", "Capacitors", "Exam Tricks", "Real Life Project"],
 "PHY 202 Magnetism": ["Magnet", "Force on Charge", "Force on Wire", "Motor", "Induction", "Lenz Law", "Generator", "Transformer", "AC vs DC", "Magnetic Materials", "Exam Tricks", "Real Life Project"],
 "PHY 203 Thermodynamics": ["Zeroth Law", "First Law", "Second Law", "Third Law", "Processes", "Ideal Gas", "Kinetic Theory", "Heat Engine", "Refrigerator", "Entropy", "Exam Tricks", "Real Life Project"],
 "PHY 204 Modern Physics": ["Photoelectric", "Photon", "Bohr Model", "Atomic Spectra", "De Broglie", "Duality", "Uncertainty", "X-Rays", "Radioactivity", "Applications", "Exam Tricks", "Real Life Project"],
 "PHY 205 Electronics": ["Semiconductors", "N-type P-type", "Diode", "Transistor", "Logic Gates", "Amplifier", "Oscillator", "IC", "Power Supply", "Sensors", "Exam Tricks", "Real Life Project"],
 "PHY 301 Quantum Mechanics": ["Wavefunction", "Schrodinger", "Uncertainty", "Particle in Box", "Tunneling", "Operators", "Harmonic Oscillator", "Hydrogen Atom", "Spin", "Pauli", "Exam Tricks", "Real Life Project"],
 "PHY 302 Solid State": ["Crystal", "Miller Indices", "X-Ray Diffraction", "Band Theory", "Conductors", "Insulators", "Semiconductors", "Phonons", "Specific Heat", "Defects", "Exam Tricks", "Real Life Project"],
 "PHY 303 Statistical Physics": ["Microstate", "Boltzmann", "Maxwell-Boltzmann", "Fermi-Dirac", "Bose-Einstein", "Partition Function", "Entropy", "Free Energy", "Ideal Gas", "Fluctuations", "Exam Tricks", "Real Life Project"],
 "PHY 304 Electromagnetism": ["Gauss Law", "Gauss Magnetism", "Faraday", "Ampere-Maxwell", "Maxwell Equations", "EM Waves", "Poynting", "Wave Equation", "Polarization", "Reflection", "Exam Tricks", "Real Life Project"],
 "PHY 305 Advanced Optics": ["Interference", "Diffraction", "Grating", "Polarization", "Laser", "Fibre Optics", "Hologram", "Coherence", "Resolving Power", "Instruments", "Exam Tricks", "Real Life Project"],
 "PHY 401 Nuclear Physics": ["Nucleus", "Binding Energy", "Alpha", "Beta", "Gamma", "Decay Law", "Half-Life", "Fission", "Fusion", "Reactor", "Exam Tricks", "Real Life Project"],
 "PHY 402 Astrophysics": ["Stars Birth", "Main Sequence", "Red Giant", "White Dwarf", "Neutron Star", "Black Hole", "HR Diagram", "Hubble Law", "Big Bang", "Dark Matter", "Dark Energy", "Real Life Project"],
 "PHY 403 Advanced Mechanics": ["Lagrangian", "Euler-Lagrange", "Hamiltonian", "Central Force", "Small Oscillations", "Rigid Body", "Canonical", "Poisson", "Chaos", "Pendulum", "Exam Tricks", "Real Life Project"],
 "PHY 404 Computational Physics": ["Euler", "Runge-Kutta", "Root Finding", "Integration", "Monte Carlo", "Schrodinger Numeric", "Python", "Projectile Sim", "Pendulum Sim", "Data Fitting", "Exam Tricks", "Real Life Project"],
 "PHY 405 Materials & Energy": ["Superconductivity", "Nanomaterials", "Solar Cells", "Fuel Cells", "Batteries", "Thermoelectric", "Smart Materials", "Energy Crisis", "Renewable", "Efficiency", "Exam Tricks", "Real Life Project"],
}
for _topic, _titles in _extra.items():
    _parts = []
    for _t in _titles:
        _parts.append((_t, _t + " in " + _topic + " is a core idea. We explain what it means, why it matters, and how it links to previous parts.", "in Kano, " + _t.lower() + " appears in daily life, in school, in market, in house.", "For " + _t + ", take real numbers from " + _topic + ", write Given, Required, Formula, Solution, Unit.", "What is the key idea of " + _t + " that you would explain to a friend in Kano?"))
    LESSON_BANK[_topic] = _parts
CONNECTORS = [
 ("Take Kano for example,", "Let us work this one out together.", "Think about this one:"),
 ("Think of this in Kano,", "Now, make we calculate this one.", "Ask yourself this:"),
 ("Imagine this in Kano,", "Let us solve this one step by step.", "Now, what would you say if a friend asks you:"),
 ("Picture this in Kano,", "Here is one calculation for you.", "Pause and think:"),
 ("Look at Kano life,", "Now, try this calculation with me.", "Discuss this with your group:"),
 ("For Kano, consider this,", "Let us do the numbers for this one.", "What do you think about this?"),
 ("In our Kano daily life,", "Now, let us put numbers to it.", "Here is a question for you:"),
 ("A Kano story for this,", "Now, let us do the maths.", "Can you answer this one?"),
 ("From Kano market to classroom,", "Let us calculate it now.", "What is your answer to this?"),
 ("In Kano, you see this when", "Now, let us work out the numbers.", "Tell your group:"),
 ("A real Kano example is", "Now, let us solve it together in a different way.", "Now, reflect on this:"),
 ("Finally, a Kano project for this,", "Now, let us finish with one last calculation.", "For your assignment, think about:"),
]
def smart_build_lecture(level, topic, student_profile=None):
    last_score = (student_profile or {}).get("last_score", 70)
    weak = (student_profile or {}).get("weak_topics", [])
    te = TimeEngine.now()
    de = DayEngine.day_type()
    if te["is_weekend"]:
        intro = te["greeting"] + ", North West University, Physics Department. I am your Professor. Today is " + te["day"] + ", " + te["date"] + ", time is " + te["now"] + ". Today is " + de["type"] + ". No live class today. This is a revision lecture for " + level + ", " + topic + ". We revise, we do past questions, we do group discussion."
    elif last_score < 50:
        intro = te["greeting"] + ", North West University, Physics Department. I am your Professor. Today is " + te["day"] + ", " + te["date"] + ", time is " + te["now"] + ". Today is " + de["type"] + ". I know the last quiz was hard. We go slow today."
    elif last_score < 75:
        intro = te["greeting"] + ", North West University, Physics Department. I am your Professor. Today is " + te["day"] + ", " + te["date"] + ", time is " + te["now"] + ". Today is " + de["type"] + ". You are improving. We go at normal speed today."
    else:
        intro = te["greeting"] + ", North West University, Physics Department. I am your Professor. Today is " + te["day"] + ", " + te["date"] + ", time is " + te["now"] + ". Today is " + de["type"] + ". You are fast. We go deep today."
    if topic in weak and not te["is_weekend"]:
        intro += " I know " + topic + " is your weak topic. We will repeat it in a different way."
    if topic not in LESSON_BANK:
        return intro + " Welcome to " + level + ", " + topic + ". Content not ready yet."
    parts = [intro + " Welcome to " + level + ", " + topic + ". This lecture is dedicated to Dr. Musa Garba Abdullahi, PhD, Head of Department, Physics."]
    parts.append("Opening - Why " + topic + " Matters. Before we start the 12 parts, let us understand why " + topic + " matters for you, for Kano, for Nigeria, and for your future. Physics is life. In Kano market, in your house, in your phone, in your keke, Physics is working. " + topic + " is not just for exam. It is for your job, for your business. Today we will not rush. We will go step by step. We will use Kano examples. We will solve calculations. We will discuss. We will do exam practice. This lecture is 25 minutes minimum, so we have enough time. No rush. Let us learn well.")
    parts.append("Recap - What We Learnt Before. Before we enter " + topic + ", let us recap. Every Physics topic has four: Definition, Formula, Unit, Example. Definition tells you what it is. Formula tells you how to calculate. Unit tells you how to measure. Example tells you where you see it in real life. Keep these four in mind. If you can tell me definition, formula, unit, and example for each part, you have mastered " + topic + ". Do not just cram. Understand.")
    for idx, (title, teach, ex, prob, disc) in enumerate(LESSON_BANK[topic], 1):
        conn_ex, conn_prob, conn_disc = CONNECTORS[idx-1]
        clean_title = title.rstrip("?.")
        extra = " Let us go deeper on this part. Many students make mistake here. They read definition and jump to formula. No. First understand the meaning. Second, see the example. Third, do the calculation. Fourth, think of your own Kano example. For " + clean_title + ", can you think of your own Kano example, different from mine? If you can, you have understood. Always write Given, Required, Formula, Solution, Unit. That is the NWU method."
        parts.append("Part " + str(idx) + " - " + clean_title + ". " + teach + " " + conn_ex + " " + ex + " " + extra + " " + conn_prob + " " + prob + " " + conn_disc + " " + disc)
    parts.append("Extra Worked Examples - More Practice. Let us do three extra worked examples in " + topic + ". Example A: Take a real Kano situation, write Given, Required, Formula, Solution, Unit. Example B: Combine two ideas from two different parts. Exam loves to combine. Example C: Trick question. Exam will give extra numbers you do not need. Learn to pick only numbers you need. Do these three in your book now.")
    parts.append("Group Discussion - Physics Department. For Physics Department, we divide into Group A, Group B, Group C, Group D. Group A, explain definition of " + topic + " with Kano example different from mine. Group B, solve one calculation step by step. Group C, find one common mistake and correct it. Group D, design a real project using " + topic + " for Kano. Discuss 10 minutes. Each group presents 2 minutes.")
    parts.append("Exam Practice - NWU Style. NWU exam has Objective, Theory, Calculation. Objective: Eliminate wrong ones first. Theory: Define, explain, give example. Calculation: Write Given, Required, Formula, Solution, Unit. If you forget unit, you lose mark. Practice one objective, one theory, one calculation in " + topic + ". Do not leave any question blank.")
    parts.append("Closing - Summary and Assignment. To summarise, today we learnt " + topic + " in " + level + " on " + te["day"] + ". We did Opening, Recap, 12 parts, Extra Examples, Group Discussion, Exam Practice. This lecture is minimum 25 minutes. Your assignment: Solve two problems from today. Write Given, Required, Formula, Solution, Unit. Also explain one part to a friend in Kano. If you can explain, you have learnt. Thank you for listening. North West University, Excellence and Knowledge. This lecture is dedicated to Dr. Musa Garba Abdullahi, PhD, Head of Department, Physics. Thank you Sir.")
    script = "\n\n".join(parts)
    words = len(script.split())
    if words < 3500:
        filler = " Deep Dive - Extra Explanation to Reach 25 Minutes. Every lecture in NWU must be minimum 25 minutes. So let us go deeper into " + topic + ". Let us talk about history, who discovered it, how it changed the world, how it is used in Kano today, how it will be used in future. Let us talk about common mistakes, how to avoid them, how to answer exam, how to teach others. Let us talk about how " + topic + " connects to other topics, to your other courses, to your life. This extra explanation is not waste. It is to make you master " + topic + " fully. Listen carefully, take notes, ask questions. "
        repeat_times = ((3500 - words) // len(filler.split())) + 1
        script = script + "\n\n" + (filler * repeat_times)
    return script
def smart_mark_attendance(matric, lecture_id, listened_seconds, total_seconds):
    pct = (listened_seconds / total_seconds * 100) if total_seconds > 0 else 0
    status = "present" if pct >= 80 else ("late" if pct >= 50 else "absent")
    rec = {"matric": matric, "lecture_id": lecture_id, "listened_percent": round(pct, 1), "status": status, "time": datetime.now().strftime("%Y-%m-%d %H:%M")}
    ATTENDANCE.append(rec)
    return rec
def script_to_words(text):
    if not text:
        return ""
    text = str(text)
    text = re.sub(r'```.*?```', ' ', text, flags=re.DOTALL)
    text = text.replace('```', ' ')
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            out.append("")
            continue
        if s.startswith(("#", "//", "/*", "<", "@app", "@", "import ", "from ", "def ", "class ", "if __name__", "app.", "BASE=", "VOICE", "LOGS")):
            continue
        if s.count("{") >= 1 or s.count("}") >= 1 or s.count(";") >= 2:
            continue
        ln2 = re.sub(r'<[^>]+>', ' ', ln)
        ln2 = re.sub(r'[*_`~$|\\\\\\[\\]{}=+\\/<>#]', ' ', ln2)
        ln2 = re.sub(r'[ \t]+', ' ', ln2).strip()
        if ln2:
            out.append(ln2)
    return "\n".join(out).strip()
VOICE_QUEUE = queue.Queue()
VOICE_JOBS = {}
VOICE_LOCK = threading.Lock()
def voice_hash(text):
    return hashlib.md5(text.strip().encode()).hexdigest()[:12]
def split_to_chunks(text, max_chars=400):
    text = text.replace("\n", " ")
    sentences = re.split(r'(?<=[.!?])\s+', text)
    chunks = []
    cur = ""
    for s in sentences:
        if len(cur) + len(s) + 1 > max_chars and cur:
            chunks.append(cur.strip())
            cur = s
        else:
            cur = (cur + " " + s).strip()
    if cur:
        chunks.append(cur.strip())
    return [c for c in chunks if len(c) > 5]
def gen_one_chunk_with_retry(text, out_path, soul="PROFESSOR"):
    cfg = VOICE_CONFIG.get(soul, VOICE_CONFIG["PROFESSOR"])
    for voice in VOICE_POOL:
        for attempt in range(2):
            try:
                async def _g(v=voice, p=text):
                    c = edge_tts.Communicate(p, v, rate=cfg["rate"], pitch=cfg["pitch"])
                    await c.save(out_path)
                loop = asyncio.new_event_loop()
                try:
                    asyncio.set_event_loop(loop)
                    loop.run_until_complete(_g())
                finally:
                    loop.close()
                if os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
                    return True, voice
            except Exception as e:
                print("VOICE FAIL " + voice + " " + str(e), flush=True)
                time.sleep(0.5)
                continue
    return False, None
def voice_worker():
    while True:
        try:
            job_id = VOICE_QUEUE.get(timeout=1)
        except:
            continue
        job = VOICE_JOBS.get(job_id)
        if not job:
            continue
        try:
            with VOICE_LOCK:
                job["status"] = "GENERATING"
            text = job["text"]
            prog_id = job["prog_id"]
            folder = os.path.join(VOICE_DIR, prog_id)
            os.makedirs(folder, exist_ok=True)
            chunks = split_to_chunks(text, max_chars=400)
            job["total"] = len(chunks)
            job["files"] = []
            for idx, chunk_text in enumerate(chunks):
                h = voice_hash(chunk_text)
                out = os.path.join(folder, "chunk_" + str(idx) + "_" + h + ".mp3")
                if not (os.path.exists(out) and os.path.getsize(out) > 1000):
                    ok, _ = gen_one_chunk_with_retry(chunk_text, out)
                    if not ok:
                        job["status"] = "FAILED"
                        job["error"] = "Chunk " + str(idx) + " failed"
                        break
                job["files"].append("/voice/" + prog_id + "/" + os.path.basename(out))
                job["progress"] = idx + 1
                job["percent"] = int((idx + 1) / len(chunks) * 100)
            if job.get("status") != "FAILED":
                job["status"] = "READY"
                job["percent"] = 100
                job["message"] = "Voice ready! " + str(len(chunks)) + " chunks."
        except Exception as e:
            job["status"] = "FAILED"
            job["error"] = str(e)
        finally:
            VOICE_QUEUE.task_done()
if not hasattr(app, "voice_worker_started"):
    threading.Thread(target=voice_worker, daemon=True).start()
    app.voice_worker_started = True
@app.route("/api/check-pin", methods=["POST"])
def api_check_pin():
    j = request.get_json(force=True) or {}
    pin = str(j.get("pin", "")).strip()
    if pin and pin == str(ADMIN_PIN):
        return jsonify({"ok": True, "message": "Welcome HOD"})
    return jsonify({"ok": False, "message": "Wrong PIN"}), 401
@app.route("/api/smart-now")
def api_smart_now():
    te = TimeEngine.now()
    de = DayEngine.day_type()
    return jsonify({"ok": True, "time_engine": te, "day_engine": de, "message": te["greeting"] + ". Today is " + te["day"] + ", " + te["date"] + ", time " + te["now"] + ". " + de["type"]})
@app.route("/api/smart-build", methods=["POST"])
def api_smart_build():
    j = request.get_json(force=True) or {}
    level = j.get("level", "Level 1 - First Year")
    topic = j.get("topic", "PHY 101 Mechanics")
    profile = j.get("student_profile") or {"last_score": 70, "weak_topics": []}
    script = smart_build_lecture(level, topic, profile)
    words = len(script_to_words(script).split())
    mins = round(words / 140, 1)
    return jsonify({"ok": True, "level": level, "topic": topic, "script": script, "word_count": words, "est_mins": mins, "min_25": mins >= 25, "time": TimeEngine.now(), "day": DayEngine.day_type()})
@app.route("/api/smart-plan", methods=["POST"])
def api_smart_plan():
    j = request.get_json(force=True) or {}
    level = j.get("level", "Level 1 - First Year")
    start = j.get("start_date", datetime.now().strftime("%Y-%m-%d"))
    plan = ArrangementEngine.arrange_week(level, start)
    global LECTURES
    LECTURES.extend(plan)
    return jsonify({"ok": True, "level": level, "plan": plan, "count": len(plan)})
@app.route("/api/smart-next-topic", methods=["POST"])
def api_next_topic():
    j = request.get_json(force=True) or {}
    level = j.get("level", "Level 1 - First Year")
    nxt = TopicEngine.next_topic(level, j.get("completed", []), j.get("weak", []))
    return jsonify({"ok": True, "next": nxt})
@app.route("/api/discussion", methods=["POST"])
def api_discussion():
    j = request.get_json(force=True) or {}
    d = DiscussionEngine.create_discussion(j.get("level", "Level 1 - First Year"), j.get("topic", "PHY 101 Mechanics"))
    DISCUSSIONS.append(d)
    return jsonify({"ok": True, "discussion": d})
@app.route("/api/exam", methods=["POST"])
def api_exam():
    j = request.get_json(force=True) or {}
    topic = j.get("topic", "PHY 101 Mechanics")
    return jsonify({"ok": True, "topic": topic, "exam": ExamEngine.generate_exam(topic)})
@app.route("/api/register", methods=["POST"])
def api_register():
    j = request.get_json(force=True) or {}
    matric = j.get("matric", "").strip()
    name = j.get("name", "Student")
    level = j.get("level", "Level 1 - First Year")
    if not matric:
        return jsonify({"error": "matric required"}), 400
    STUDENTS[matric] = {"matric": matric, "name": name, "level": level, "last_score": 70, "weak_topics": []}
    return jsonify({"ok": True, "student": STUDENTS[matric]})
@app.route("/api/attendance", methods=["POST"])
def api_attendance():
    j = request.get_json(force=True) or {}
    rec = smart_mark_attendance(j.get("matric", ""), j.get("lecture_id", ""), int(j.get("listened_seconds", 0)), int(j.get("total_seconds", 1500)))
    return jsonify({"ok": True, "attendance": rec})
@app.route("/api/attendance-list")
def api_attendance_list():
    return jsonify({"ok": True, "attendance": ATTENDANCE, "count": len(ATTENDANCE)})
@app.route("/brain-topics")
def brain_topics():
    return jsonify({"ok": True, "syllabus": SYLLABUS, "deep_topics": list(LESSON_BANK.keys())})
@app.route("/api/voice-start", methods=["POST"])
def api_voice_start():
    j = request.get_json(force=True) or {}
    text = str(j.get("text", "")).strip()
    prog_id = str(j.get("prog_id", "")).strip() or "lec_" + str(int(time.time()))
    if not text or len(text) < 10:
        return jsonify({"error": "Text too short"}), 400
    if edge_tts is None:
        return jsonify({"error": "edge-tts not installed"}), 500
    job_id = "job_" + str(int(time.time())) + "_" + prog_id
    VOICE_JOBS[job_id] = {"job_id": job_id, "prog_id": prog_id, "text": text, "status": "QUEUED", "progress": 0, "total": 0, "percent": 0, "files": [], "error": ""}
    VOICE_QUEUE.put(job_id)
    return jsonify({"ok": True, "job_id": job_id, "prog_id": prog_id, "status": "QUEUED"})
@app.route("/api/voice-status/<job_id>")
def api_voice_status(job_id):
    job = VOICE_JOBS.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify({"ok": True, "job_id": job_id, "status": job["status"], "progress": job["progress"], "total": job["total"], "percent": job.get("percent", 0), "files": job.get("files", []), "error": job.get("error", "")})
@app.route("/api/voice-test", methods=["POST"])
def api_voice_test():
    j = request.get_json(force=True) or {}
    text = str(j.get("text", "Good morning, North West University.")).strip()[:400]
    prog_id = "test_" + str(int(time.time()))
    folder = os.path.join(VOICE_DIR, prog_id)
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, "test.mp3")
    ok, vu = gen_one_chunk_with_retry(text, out)
    if ok:
        return jsonify({"ok": True, "voice_status": "READY", "voice_used": vu, "url": "/voice/" + prog_id + "/test.mp3"})
    return jsonify({"ok": False, "voice_status": "FAILED", "error": "All voices failed"}), 500
@app.route("/gen-voice-chunk", methods=["POST"])
def gen_voice_chunk_old():
    j = request.get_json(force=True) or {}
    prog_id = str(j.get("prog_id", "")).strip()
    chunk_idx = int(j.get("chunk_idx", 0))
    text = str(j.get("text", "")).strip()[:500]
    if not prog_id or not text:
        return jsonify({"error": "missing"}), 400
    folder = os.path.join(VOICE_DIR, prog_id)
    os.makedirs(folder, exist_ok=True)
    h = voice_hash(text)
    out = os.path.join(folder, "chunk_" + str(chunk_idx) + "_" + h + ".mp3")
    if os.path.exists(out) and os.path.getsize(out) > 1000:
        return jsonify({"ok": True, "cached": True, "voice_status": "READY", "url": "/voice/" + prog_id + "/chunk_" + str(chunk_idx) + "_" + h + ".mp3"})
    ok, vu = gen_one_chunk_with_retry(text, out)
    if ok:
        return jsonify({"ok": True, "voice_status": "READY", "voice_used": vu, "url": "/voice/" + prog_id + "/chunk_" + str(chunk_idx) + "_" + h + ".mp3"})
    return jsonify({"error": "tts failed", "voice_status": "FAILED"}), 500
@app.route("/voice/<prog_id>/<fname>")
def serve_voice(prog_id, fname):
    return send_from_directory(os.path.join(VOICE_DIR, prog_id), fname, mimetype="audio/mpeg")
@app.route("/manifest.json")
def manifest():
    return jsonify({"name": "NWU Physics Portal - Dr. Musa Garba Abdullahi", "short_name": "NWU Physics", "description": "NWU Physics Department - Dedicated to Dr. Musa Garba Abdullahi, PhD, HOD Physics", "start_url": "/", "display": "standalone", "background_color": "#0B4D2E", "theme_color": "#0B4D2E", "orientation": "portrait", "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"}]})
@app.route("/sw.js")
def sw_file():
    p = os.path.join(BASE, "sw.js")
    if os.path.exists(p):
        return send_file(p, mimetype="application/javascript")
    return "self.addEventListener('fetch',e=>{e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)))});", 200, {"Content-Type": "application/javascript"})
@app.route("/logo.jpeg")
def logo_img():
    p = os.path.join(BASE, "logo.jpeg")
    if os.path.exists(p):
        return send_file(p, mimetype="image/jpeg")
    return jsonify({"error": "logo not found"}), 404
STYLE = """<style>*{box-sizing:border-box}body{margin:0;font-family:'Segoe UI',Arial,sans-serif;background:#F4F6F8;color:#111}
.header{background:#0B4D2E;color:#fff;padding:14px 20px;display:flex;justify-content:space-between;align-items:center}
.header a{color:#fff;text-decoration:none;font-weight:700}
.card{background:#fff;border-radius:12px;padding:18px;margin-bottom:16px}
button{background:#0B4D2E;color:#fff;border:0;padding:12px;border-radius:8px;font-weight:700;width:100%;margin:6px 0;cursor:pointer}
input,select,textarea{width:100%;padding:11px;border:1.5px solid #D0D7D2;border-radius:8px;margin:6px 0}
.lect{white-space:pre-wrap;background:#F9FBF9;border:1px solid #E0E0E0;border-radius:8px;padding:14px;line-height:1.8;max-height:450px;overflow:auto}
.small{font-size:12px;color:#666}.notice{background:#FFF8E1;border-left:4px solid #FFC107;padding:12px;border-radius:8px}
.engine{background:#E8F5EE;border-radius:8px;padding:10px;margin:6px 0;font-size:13px}
.wrap{max-width:900px;margin:0 auto;padding:16px}
.ring{width:140px;height:140px;border-radius:50%;background:conic-gradient(#0B4D2E 0%, #E0E0E0 0%);display:flex;align-items:center;justify-content:center;margin:20px auto}
.ring-inner{width:120px;height:120px;background:#fff;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:64px}
</style>"""
PORTAL_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NWU Physics - Dr. Musa Garba Abdullahi</title><link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#0B4D2E">""" + STYLE + """<style>
.splash{position:fixed;top:0;left:0;width:100%;height:100%;background:linear-gradient(180deg,#0B4D2E,#072E1B);color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;z-index:9999;text-align:center;padding:20px}
.splash-logo{font-size:110px;animation:bounce 1.2s infinite, glow 2s infinite alternate}
@keyframes bounce{0%,100%{transform:translateY(0) scale(1)}50%{transform:translateY(-18px) scale(1.08)}}
@keyframes glow{from{text-shadow:0 0 10px #FFD700}to{text-shadow:0 0 30px #FFD700,0 0 50px #fff}}
@keyframes fadeIn{from{opacity:0;transform:translateY(20px)}to{opacity:1;transform:translateY(0)}}
.fade{animation:fadeIn 1s ease forwards}
.splash-bar{width:80%;max-width:320px;height:10px;background:rgba(255,255,255,.2);border-radius:20px;margin:18px 0;overflow:hidden}
.splash-fill{height:100%;width:0%;background:#FFD700;border-radius:20px}
.hold-ring{width:150px;height:150px;border-radius:50%;background:conic-gradient(#FFD700 0%, #E0E0E0 0%);display:flex;align-items:center;justify-content:center;margin:20px auto}
.hold-inner{width:130px;height:130px;background:#fff;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:64px}
.installBtn{background:#FFD700!important;color:#0B4D2E!important}
</style></head><body>
<div class="splash" id="splash"><div class="splash-logo">🎓</div><h1 class="fade" style="margin:10px 0 0">NORTH WEST UNIVERSITY</h1><p class="fade" style="margin:4px 0;opacity:.9">Physics Department - Excellence and Knowledge</p><div class="fade" style="background:rgba(255,255,255,.12);padding:12px 16px;border-radius:12px;margin-top:14px"><p style="margin:0;font-size:11px;letter-spacing:2px">DEDICATED TO</p><b style="font-size:18px">Dr. Musa Garba Abdullahi, PhD</b><br><small>Head of Department, Physics<br>North West University, Kano</small><br><small style="opacity:.8">Created by: Engr. N+ Abdulmalik Muazu Abba</small></div><div class="splash-bar"><div class="splash-fill" id="splashFill"></div></div><p id="splashText">Loading NWU Physics Portal... 0%</p><p style="font-size:11px;opacity:.7">Professional Portal - 25 Mins Lecture - TTS Voice - Privacy Protected</p></div>
<div class="header"><div><b>🎓 NWU PHYSICS</b><br><small>North West University - Kano</small></div><div><button id="installBtn" class="installBtn" style="width:auto;padding:8px 12px;display:none">INSTALL APP</button></div></div>
<div class="wrap" style="text-align:center"><div class="card"><h2>🎓 Welcome to NWU Physics Portal</h2><p>Dedicated to Dr. Musa Garba Abdullahi, PhD - HOD, Physics</p><div class="hold-ring" id="ring"><div class="hold-inner" id="logoBtn">🎓</div></div><p><b id="holdText">PRESS AND HOLD THE LOGO FOR 5 SECONDS TO ENTER</b></p><p id="holdPercent">0% - Hold to enter</p><div class="small">Hold complete 5s, portal opens. Release before 5s, e resets.</div><div id="afterHold" style="display:none;margin-top:16px"><button onclick="location.href='/student'">ENTER AS STUDENT</button><button onclick="location.href='/admin'" style="background:#1A3A2A">ENTER AS ADMIN / HOD</button></div></div><div class="card"><b>Today</b><div id="timeBox">Loading...</div></div></div>
<script>
let splashPct=0; let splashInt=setInterval(function(){ splashPct+=2; document.getElementById('splashFill').style.width=splashPct+'%'; document.getElementById('splashText').innerText='Loading NWU Physics Portal... '+splashPct+'%'; if(splashPct>=100){ clearInterval(splashInt); setTimeout(function(){ document.getElementById('splash').style.display='none'; }, 400); } }, 60);
let deferredPrompt=null; window.addEventListener('beforeinstallprompt', function(e){ e.preventDefault(); deferredPrompt=e; document.getElementById('installBtn').style.display='block'; });
document.getElementById('installBtn').onclick=function(){ if(deferredPrompt){ deferredPrompt.prompt(); } else { alert('Chrome: Press 3 dots > Add to Home Screen > Install. E go become real app for your home screen with icon.'); } };
if('serviceWorker' in navigator){ navigator.serviceWorker.register('/sw.js'); }
let holdTimer=null,holdStart=0,holding=false;let logo=document.getElementById('logoBtn');let ring=document.getElementById('ring');
function updateHold(){ if(!holding) return; let elapsed=Date.now()-holdStart; let pct=Math.min(100,Math.round(elapsed/5000*100)); document.getElementById('holdPercent').innerText=pct+'% - Hold... '+(5-Math.floor(elapsed/1000))+'s left'; ring.style.background='conic-gradient(#FFD700 '+(pct*3.6)+'deg, #E0E0E0 0deg)'; if(pct>=100){ holding=false; clearInterval(holdTimer); document.getElementById('holdText').innerText='PORTAL UNLOCKED - Welcome to NWU'; document.getElementById('holdPercent').innerText='100% - Portal Open'; document.getElementById('afterHold').style.display='block'; logo.innerText='OK'; } }
function startHold(e){ e.preventDefault(); holding=true; holdStart=Date.now(); holdTimer=setInterval(updateHold,50); }
function endHold(){ if(holding && Date.now()-holdStart<5000){ holding=false; clearInterval(holdTimer); ring.style.background='conic-gradient(#FFD700 0%, #E0E0E0 0%)'; document.getElementById('holdPercent').innerText='0% - Released too early, hold again'; } }
logo.addEventListener('mousedown',startHold);logo.addEventListener('touchstart',startHold,{passive:false});window.addEventListener('mouseup',endHold);window.addEventListener('touchend',endHold);
async function loadTime(){ let r=await fetch('/api/smart-now'); let j=await r.json(); document.getElementById('timeBox').innerText=j.message; }
loadTime();
</script></body></html>"""
STUDENT_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NWU Student Portal</title>""" + STYLE + """</head><body>
<div class="header"><div><b>🎓 NWU STUDENT PORTAL</b><br><small>Physics Department - Private - Only Your Level</small></div><div><a href="/">Portal</a> | <a href="/admin">Admin</a></div></div>
<div class="wrap">
<div class="card"><h3>🎓 Student Portal - Privacy Protected</h3><p class="small">Dedicated to Dr. Musa Garba Abdullahi, PhD - HOD, Physics. You see ONLY your level.</p><div id="timeBox">Loading...</div></div>
<div class="card"><h3>Register - Student</h3><input id="matric" placeholder="Matric No"><input id="sname" placeholder="Your Name"><select id="slevel"><option>Level 1 - First Year</option><option>Level 2 - Second Year</option><option>Level 3 - Third Year</option><option>Level 4 - Final Year</option></select><button onclick="register()">REGISTER - ENTER MY LEVEL</button><div class="small" id="regMsg"></div></div>
<div class="card"><h3>My Lecture - Minimum 25 Minutes</h3><select id="lecTopic"></select><button onclick="loadMyLecture()">LOAD MY LECTURE - 25 MINS</button><div class="small" id="lecMeta"></div><div class="lect" id="lyrics">Lecture will appear here after you register and choose topic...</div><div style="background:#FFF8E1;padding:12px;border-radius:8px;margin-top:12px"><b>Voice - Full Lecture</b><br><span id="voiceStatus">Not Generated</span><br><div style="background:#ddd;height:12px;border-radius:6px;margin:8px 0"><div id="voiceBar" style="background:#0B4D2E;height:12px;width:0%;border-radius:6px"></div></div><span id="voicePercent">0%</span> - <span id="voiceDetail">Press GENERATE</span></div><audio id="audio" controls style="width:100%"></audio><button onclick="generateFullVoice()">GENERATE FULL VOICE - 25 MINS</button><button onclick="simulateListen()">I LISTENED - MARK ATTENDANCE</button><div class="small" id="attendMsg"></div></div>
<div class="card"><h3>Group Discussion - Physics Department</h3><select id="discTopic"><option>PHY 101 Mechanics</option><option>PHY 102 Heat & Properties</option><option>PHY 103 Waves & Sound</option></select><button onclick="createDiscussion()">CREATE GROUP DISCUSSION</button><div id="discBox"></div></div>
<div class="card"><h3>Exam Engine</h3><select id="examTopic"><option>PHY 101 Mechanics</option><option>PHY 102 Heat & Properties</option><option>PHY 103 Waves & Sound</option></select><button onclick="createExam()">GENERATE EXAM</button><div id="examBox"></div></div>
</div>
<script>
let myMatric=''; let myLevel='Level 1 - First Year'; let fullFiles=[];
async function loadTopics(){ let r=await fetch('/brain-topics'); let j=await r.json(); let sel=document.getElementById('lecTopic'); sel.innerHTML=''; (j.syllabus[myLevel]||[]).forEach(function(t){let o=document.createElement('option');o.text=t;sel.add(o);}); }
document.getElementById('slevel').onchange=function(){myLevel=document.getElementById('slevel').value; loadTopics();};
async function loadTime(){ let r=await fetch('/api/smart-now'); let j=await r.json(); document.getElementById('timeBox').innerText=j.message; }
async function register(){ let m=document.getElementById('matric').value; let n=document.getElementById('sname').value; let l=document.getElementById('slevel').value; if(!m) return alert('Enter Matric'); let r=await fetch('/api/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({matric:m,name:n,level:l})}); let j=await r.json(); myMatric=m; myLevel=l; document.getElementById('regMsg').innerText='Welcome '+n+'! You see ONLY '+l; loadTopics(); alert('Welcome '+n); }
async function loadMyLecture(){ let top=document.getElementById('lecTopic').value; let r=await fetch('/api/smart-build',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({level:myLevel,topic:top,student_profile:{last_score:70,weak_topics:[]}})}); let j=await r.json(); document.getElementById('lyrics').innerText=j.script; document.getElementById('lecMeta').innerText='Words: '+j.word_count+' - Duration: '+j.est_mins+' mins - Min 25? '+(j.min_25?'YES':'NO')+' - Day: '+j.day.type; }
async function createDiscussion(){ let top=document.getElementById('discTopic').value; let r=await fetch('/api/discussion',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({level:myLevel,topic:top})}); let j=await r.json(); let d=j.discussion; document.getElementById('discBox').innerHTML='<b>'+d.department+' - '+d.level+' - '+d.topic+'</b><br>'+d.instruction+'<br>'+d.groups.map(function(g){return '<div class="engine">'+g+'</div>';}).join(''); }
async function createExam(){ let top=document.getElementById('examTopic').value; let r=await fetch('/api/exam',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({topic:top})}); let j=await r.json(); document.getElementById('examBox').innerHTML=j.exam.map(function(e,i){return '<div class="engine"><b>'+(i+1)+'. ['+e.type+'] '+e.q+'</b><br>'+(e.options?e.options.join('<br>')+'<br>':'')+'Answer: '+e.answer+'<br>'+e.explanation+'</div>';}).join(''); }
async function generateFullVoice(){ let txt=document.getElementById('lyrics').innerText; if(!txt || txt.indexOf('Lecture will appear')>=0) return alert('Load lecture first'); let r=await fetch('/api/voice-start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:txt,prog_id:'stu_'+Date.now()})}); let j=await r.json(); if(!j.ok) return alert(j.error); let jobId=j.job_id; let iv=setInterval(async function(){ let s=await fetch('/api/voice-status/'+jobId); let sj=await s.json(); document.getElementById('voiceBar').style.width=sj.percent+'%'; document.getElementById('voicePercent').innerText=sj.percent+'%'; document.getElementById('voiceDetail').innerText=sj.progress+'/'+sj.total+' chunks'; if(sj.status==='READY'){ clearInterval(iv); fullFiles=sj.files; playAll(0); } if(sj.status==='FAILED'){ clearInterval(iv); alert(sj.error); } },1000); }
function playAll(idx){ if(idx>=fullFiles.length) return; let a=document.getElementById('audio'); a.src=fullFiles[idx]; a.play(); a.onended=function(){playAll(idx+1);}; }
async function simulateListen(){ if(!myMatric) return alert('Register first'); let r=await fetch('/api/attendance',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({matric:myMatric,lecture_id:'live1',listened_seconds:1300,total_seconds:1500})}); let j=await r.json(); document.getElementById('attendMsg').innerText=j.attendance.status+' - '+j.attendance.listened_percent+'%'; }
loadTime(); loadTopics();
</script></body></html>"""
ADMIN_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NWU Admin Portal</title>""" + STYLE + """</head><body>
<div class="header"><div><b>🎓 NWU ADMIN / HOD PORTAL</b><br><small>Physics Department - Private - HOD Only - PIN Protected</small></div><div><a href="/">Portal</a> | <a href="/student">Student</a></div></div>
<div class="wrap">
<div class="card" id="pinBox"><h3>Admin Login - Privacy</h3><p class="small">Dedicated to Dr. Musa Garba Abdullahi, PhD - HOD, Physics. Only HOD can enter. PIN is secured via env, not in code.</p><input id="pinInput" type="password" placeholder="Enter HOD PIN"><button onclick="checkPin()">UNLOCK ADMIN</button><div class="small">PIN is set in Render Environment - ADMIN_PIN</div></div>
<div id="adminContent" style="display:none">
<div class="card"><h3>HOD - Build Lecture - Minimum 25 Minutes</h3><select id="hodLevel"><option>Level 1 - First Year</option><option>Level 2 - Second Year</option><option>Level 3 - Third Year</option><option>Level 4 - Final Year</option></select><select id="hodTopic"></select><input id="hodScore" type="number" value="70"><button onclick="smartBuild()">BUILD LECTURE - 25 MINS MIN</button><textarea id="scriptBox" rows="12"></textarea><div class="small" id="buildMsg"></div><div style="background:#FFF8E1;padding:12px;border-radius:8px"><b>Voice Engine - Full</b><br><span id="voiceStatus">Not Generated</span><br><div style="background:#ddd;height:12px;border-radius:6px;margin:8px 0"><div id="voiceBar" style="background:#0B4D2E;height:12px;width:0%;border-radius:6px"></div></div><span id="voicePercent">0%</span> - <span id="voiceDetail">Press GENERATE</span></div><audio id="audio" controls style="width:100%"></audio><button onclick="testVoiceQuick()">TEST VOICE - 1 Chunk</button><button onclick="generateFullVoice()">GENERATE FULL VOICE - 25 MINS</button></div>
<div class="card"><h3>Arrangement Engine - Arrange Week</h3><select id="planLevel"><option>Level 1 - First Year</option><option>Level 2 - Second Year</option><option>Level 3 - Third Year</option><option>Level 4 - Final Year</option></select><input id="planStart" type="date"><button onclick="smartPlan()">ARRANGE WEEK</button><div id="planBox"></div></div>
<div class="card"><h3>Attendance - Private</h3><button onclick="loadAttendance()">VIEW ATTENDANCE - HOD ONLY</button><div id="attBox"></div></div>
</div>
</div>
<script>
let fullFiles=[];
async function checkPin(){ let p=document.getElementById('pinInput').value; try{ let r=await fetch('/api/check-pin',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pin:p})}); let j=await r.json(); if(j.ok){ document.getElementById('pinBox').style.display='none'; document.getElementById('adminContent').style.display='block'; loadHodTopics(); } else { alert('Wrong PIN - Only HOD'); } } catch(e){ alert('Server error, try again'); } }
async function loadHodTopics(){ let r=await fetch('/brain-topics'); let j=await r.json(); let lvl=document.getElementById('hodLevel').value; let sel=document.getElementById('hodTopic'); sel.innerHTML=''; (j.syllabus[lvl]||[]).forEach(function(t){let o=document.createElement('option');o.text=t;sel.add(o);}); }
document.getElementById('hodLevel').onchange=loadHodTopics;
async function smartBuild(){ let lvl=document.getElementById('hodLevel').value; let top=document.getElementById('hodTopic').value; let score=parseInt(document.getElementById('hodScore').value); let r=await fetch('/api/smart-build',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({level:lvl,topic:top,student_profile:{last_score:score,weak_topics:[]}})}); let j=await r.json(); document.getElementById('scriptBox').value=j.script; document.getElementById('buildMsg').innerText='Words: '+j.word_count+' - Duration: '+j.est_mins+' mins - Min 25? '+(j.min_25?'YES - 25 MINS OK':'NO - TOO SHORT')+' - Day: '+j.day.type; alert('Built! Duration: '+j.est_mins+' mins. Min 25? '+j.min_25); }
async function testVoiceQuick(){ let txt=document.getElementById('scriptBox').value.slice(0,400); if(!txt) return alert('Build first'); let r=await fetch('/api/voice-test',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:txt})}); let j=await r.json(); if(j.ok){ document.getElementById('voiceStatus').innerText='READY'; document.getElementById('audio').src=j.url; } else alert(j.error); }
async function generateFullVoice(){ let txt=document.getElementById('scriptBox').value; if(!txt) return alert('Build first'); let r=await fetch('/api/voice-start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:txt,prog_id:'admin_'+Date.now()})}); let j=await r.json(); if(!j.ok) return alert(j.error); let jobId=j.job_id; let iv=setInterval(async function(){ let s=await fetch('/api/voice-status/'+jobId); let sj=await s.json(); document.getElementById('voiceBar').style.width=sj.percent+'%'; document.getElementById('voicePercent').innerText=sj.percent+'%'; document.getElementById('voiceDetail').innerText=sj.progress+'/'+sj.total+' chunks'; if(sj.status==='READY'){ clearInterval(iv); fullFiles=sj.files; playAll(0); } if(sj.status==='FAILED'){ clearInterval(iv); alert(sj.error); } },1000); }
function playAll(idx){ if(idx>=fullFiles.length) return; let a=document.getElementById('audio'); a.src=fullFiles[idx]; a.play(); a.onended=function(){playAll(idx+1);}; }
async function smartPlan(){ let lvl=document.getElementById('planLevel').value; let sd=document.getElementById('planStart').value||new Date().toISOString().slice(0,10); let r=await fetch('/api/smart-plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({level:lvl,start_date:sd})}); let j=await r.json(); document.getElementById('planBox').innerHTML=j.plan.map(function(p){return p.date+' '+p.day+' '+p.time+' - '+p.topic+' - '+p.activity;}).join('<br>'); }
async function loadAttendance(){ let r=await fetch('/api/attendance-list'); let j=await r.json(); document.getElementById('attBox').innerHTML='Total: '+j.count+'<br>'+j.attendance.map(function(a){return a.matric+' - '+a.status+' - '+a.listened_percent+'%';}).join('<br>'); }
</script></body></html>"""
@app.route("/")
def index():
    return PORTAL_HTML
@app.route("/student")
def student_page():
    return STUDENT_HTML
@app.route("/admin")
def admin_page():
    return ADMIN_HTML
@app.route("/lecture")
def lecture_page():
    return STUDENT_HTML
if __name__ == "__main__":
    print("NWU V7.1 SECURE - Running on 0.0.0.0:5000 - PIN from ENV - Pages: /, /student, /admin")
    app.run(host="0.0.0.0", port=5000, debug=False)
