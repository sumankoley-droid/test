"""Fictional tutors, students and reviews for app.scripts.seed_demo.

Every person here is made up. One tutor per record keeps the table easy to scan and edit.
"""

# ruff: noqa: E501
# fmt: off

from typing import NamedTuple


class Student(NamedTuple):
    name: str
    gender: str  # "f" or "m": parents write "my daughter" or "my son"


class Tutor(NamedTuple):
    name: str
    gender: str  # "f" or "m": students write "ma'am" or "sir" in reviews
    subjects: list[str]
    classes: list[str]  # classes and boards
    qualification: str
    years: int  # teaching experience
    monthly_fee: int  # rupees
    one_time_fee: int | None
    per_class_fee: int | None
    mode: str  # online, offline or both
    city: str
    area: str
    bio: str


TUTORS = [
    Tutor("Ananya Sharma", "f", ["Maths", "Physics"], ["Class 9-10 CBSE", "Class 11-12 CBSE"], "M.Sc. Mathematics, B.Ed.", 9, 3500, 7000, None, "both", "Kolkata", "Salt Lake",
          "I teach Maths and Physics to CBSE students in classes 9 to 12. Every chapter ends with a short test, and from January we work through past board papers."),
    Tutor("Sourav Ghosh", "m", ["Chemistry"], ["Class 11-12 CBSE", "Class 11-12 ISC", "NEET"], "M.Sc. Chemistry", 12, 4500, None, None, "offline", "Kolkata", "Behala",
          "Organic and physical chemistry for classes 11 and 12, with a separate weekly batch for NEET numericals."),
    Tutor("Nandini Bose", "f", ["English", "Bengali"], ["Class 6-10 WBBSE", "Class 6-10 ICSE"], "M.A. English, B.Ed.", 7, 2200, None, None, "both", "Kolkata", "Gariahat",
          "Grammar, writing and literature for middle and high school. I set one essay a week and return it with corrections the same week."),
    Tutor("Ishita Chatterjee", "f", ["Biology"], ["Class 11-12 ISC", "NEET"], "M.Sc. Zoology", 6, 4000, None, 600, "online", "Kolkata", "New Town",
          "Biology for class 11, 12 and NEET with labelled diagrams, chapter summaries and timed MCQ practice."),
    Tutor("Vikram Singh", "m", ["Maths"], ["Class 11-12 CBSE", "JEE Main"], "B.Tech (Mechanical), M.Sc. Mathematics", 11, 6000, None, None, "online", "Delhi", "Dwarka",
          "Calculus, algebra and coordinate geometry for class 11, 12 and JEE Main. Weekly problem sheets with full worked solutions."),
    Tutor("Neha Kapoor", "f", ["Accountancy", "Economics", "Business Studies"], ["Class 11-12 CBSE (Commerce)"], "M.Com, B.Ed.", 8, 3500, None, None, "both", "Delhi", "Lajpat Nagar",
          "Commerce subjects for classes 11 and 12, with sample-paper practice from November onwards."),
    Tutor("Abhishek Mishra", "m", ["Hindi", "Sanskrit"], ["Class 6-10 CBSE"], "M.A. Hindi, B.Ed.", 10, 1800, None, None, "offline", "Lucknow", "Gomti Nagar",
          "Hindi grammar, letter and essay writing, and Sanskrit for classes 6 to 10."),
    Tutor("Pooja Desai", "f", ["Maths", "Science"], ["Class 6-8 ICSE", "Class 6-8 CBSE"], "B.Sc., B.Ed.", 5, 2000, None, None, "offline", "Mumbai", "Borivali",
          "Maths and Science for classes 6 to 8, taught with everyday examples and small experiments at home."),
    Tutor("Siddharth Menon", "m", ["Computer Science", "Maths"], ["Class 11-12 CBSE", "Class 9-10 ICSE"], "B.Tech (Computer Science)", 4, 3800, None, None, "online", "Mumbai", "Powai",
          "Python and Java for board computer science, with small programming projects alongside the syllabus."),
    Tutor("Karan Malhotra", "m", ["Physics"], ["Class 11-12 CBSE", "JEE Main"], "M.Sc. Physics", 13, 6500, 12000, None, "both", "Mumbai", "Andheri West",
          "Physics for class 11, 12 and JEE Main: concepts first, then graded problems from easy to advanced."),
    Tutor("Priya Nair", "f", ["English"], ["Class 6-10 CBSE", "Spoken English"], "M.A. English Literature, CELTA", 10, 2500, None, 500, "online", "Bengaluru", "Indiranagar",
          "Reading, writing and spoken English for school students, in small online groups of up to four."),
    Tutor("Aditya Rao", "m", ["Maths"], ["Class 9-10 Karnataka State Board", "Class 9-10 CBSE"], "M.Sc. Mathematics", 6, 2800, None, None, "offline", "Bengaluru", "Jayanagar",
          "Maths for classes 9 and 10. Regular revision tests, and one-to-one doubt clearing on weekends."),
    Tutor("Kavya Reddy", "f", ["Chemistry", "Biology"], ["Class 11-12 CBSE", "NEET"], "M.Sc. Biochemistry", 5, 4200, None, None, "both", "Hyderabad", "Kukatpally",
          "Chemistry and Biology for NEET aspirants, with daily practice questions and a mock test every month."),
    Tutor("Farhan Qureshi", "m", ["Physics", "Maths"], ["Class 11-12 Telangana Board", "JEE Main"], "B.Tech (Electrical)", 7, 5000, None, None, "online", "Hyderabad", "Banjara Hills",
          "Physics and Maths for intermediate students and JEE Main, with a recorded summary of every class."),
    Tutor("Meera Krishnan", "f", ["Maths", "Science"], ["Class 6-10 Tamil Nadu State Board", "Class 6-10 CBSE"], "M.Sc. Physics, B.Ed.", 14, 2400, None, None, "offline", "Chennai", "Adyar",
          "Maths and Science for classes 6 to 10. Parents get a short progress note from me every month."),
    Tutor("Divya Pillai", "f", ["English", "Maths", "EVS"], ["Class 1-5 CBSE", "Class 1-5 ICSE"], "B.A., D.El.Ed.", 8, 1500, None, None, "offline", "Kochi", "Kakkanad",
          "Primary classes 1 to 5: reading, handwriting, maths basics and EVS, with homework help every day."),
    Tutor("Tanvi Joshi", "f", ["Economics", "Political Science"], ["Class 11-12 Maharashtra HSC", "Class 11-12 CBSE"], "M.A. Economics", 6, 3000, None, None, "online", "Pune", "Aundh",
          "Economics and Political Science for classes 11 and 12, with answer-writing practice for the board exams."),
    Tutor("Arjun Mehta", "m", ["Computer Science"], ["Class 11-12 CBSE", "Class 9-10 CBSE"], "MCA", 9, 4000, None, None, "both", "Pune", "Kothrud",
          "Board computer science and Python from scratch. Every student finishes the course with three small projects."),
    Tutor("Gaurav Patel", "m", ["Maths", "Science"], ["Class 8-10 GSEB", "Class 8-10 CBSE"], "B.Sc., B.Ed.", 10, 2200, None, None, "offline", "Ahmedabad", "Satellite",
          "Maths and Science for classes 8 to 10, with a chapter test every Saturday."),
    Tutor("Ritu Saxena", "f", ["History", "Geography", "Civics"], ["Class 6-10 CBSE"], "M.A. History, B.Ed.", 12, 2000, None, None, "both", "Jaipur", "Malviya Nagar",
          "Social science for classes 6 to 10, with maps, timelines and short notes for quick revision."),
    Tutor("Manish Agarwal", "m", ["Accountancy"], ["Class 11-12 CBSE", "CA Foundation"], "M.Com, CA Inter", 9, 4500, 9000, None, "online", "Kolkata", "Dum Dum",
          "Accountancy for classes 11 and 12 and CA Foundation, with full solutions to past papers."),
    Tutor("Rohit Verma", "m", ["Physics", "Chemistry"], ["Class 9-10 CBSE", "Class 11-12 CBSE"], "M.Sc. Physics", 5, 3200, None, None, "offline", "Chandigarh", "Sector 22",
          "Physics and Chemistry for classes 9 to 12, with numericals worked in every class."),
    Tutor("Sneha Iyer", "f", ["Biology", "Chemistry"], ["Class 9-10 ICSE", "NEET Foundation"], "M.Sc. Botany", 7, 3600, None, None, "online", "Chennai", "Anna Nagar",
          "Biology and Chemistry for ICSE and NEET foundation, with a revision worksheet after every chapter."),
    Tutor("Bidisha Das", "f", ["Maths", "Assamese"], ["Class 6-10 Assam Board"], "M.Sc. Mathematics", 6, 1800, None, None, "offline", "Guwahati", "Beltola",
          "Maths and Assamese for Assam Board students in classes 6 to 10."),
    Tutor("Subhashree Panda", "f", ["Science", "Odia"], ["Class 6-10 BSE Odisha"], "M.Sc. Chemistry, B.Ed.", 8, 1900, None, None, "both", "Bhubaneswar", "Saheed Nagar",
          "Science and Odia for classes 6 to 10 under the Odisha board."),
]

# Waiting for verification: they fill the admin's queue but never appear in search.
PENDING_TUTORS = [
    Tutor("Rahul Banerjee", "m", ["Chemistry"], ["Class 11-12 WBCHSE"], "M.Sc. Chemistry", 3, 3000, None, None, "offline", "Kolkata", "Jadavpur",
          "Chemistry for higher secondary students, with practical notebook help."),
    Tutor("Harpreet Kaur", "f", ["English"], ["Class 6-10 PSEB", "Class 6-10 CBSE"], "M.A. English", 4, 2000, None, None, "both", "Chandigarh", "Sector 35",
          "English grammar and writing for classes 6 to 10."),
    Tutor("Imran Sheikh", "m", ["Maths"], ["Class 9-10 Maharashtra SSC"], "B.Sc. Mathematics", 2, 1800, None, None, "offline", "Mumbai", "Thane West",
          "Maths for SSC students, chapter by chapter with daily homework."),
]

STUDENTS = [
    Student("Aarav Gupta", "m"), Student("Diya Sen", "f"), Student("Kabir Joshi", "m"), Student("Ira Kulkarni", "f"),
    Student("Vihaan Reddy", "m"), Student("Saanvi Mukherjee", "f"), Student("Reyansh Das", "m"), Student("Myra Shah", "f"),
    Student("Advait Nair", "m"), Student("Anika Roy", "f"), Student("Arnav Bhat", "m"), Student("Siya Bhattacharya", "f"),
    Student("Dhruv Khanna", "m"), Student("Tara Menon", "f"), Student("Ayaan Khan", "m"), Student("Riya Dutta", "f"),
    Student("Krish Agarwal", "m"), Student("Navya Rao", "f"),
]

# Templates. {first} and {honorific}: the tutor ("Kavya ma'am", "Vikram sir"). {child}, {he}
# and {He}: the student, as a parent writes about them. {subject}: the booking's subject.
REVIEWS = {
    5: [
        "{first} explains {subject} slowly and checks that you have understood before moving on.",
        "My {child}'s {subject} marks went up steadily this year. The weekly tests really helped.",
        "Very punctual and always well prepared. The notes are easy to revise from before exams.",
        "The extra doubt sessions before the exams were extremely helpful. Highly recommended.",
        "{first} {honorific} made {subject} interesting for my {child}. {He} looks forward to every class.",
        "Clear explanations and lots of practice questions. I finally feel confident in {subject}.",
        "Classes always started on time, and the chapter notes helped a lot during revision.",
    ],
    4: [
        "Good teacher with a lot of patience. Homework is checked every week.",
        "Strong on concepts. Sometimes the classes ran a little over time, but it was worth it.",
        "Helpful notes and regular tests. Would like a few more revision classes before exams.",
        "{first} {honorific} knows {subject} very well. My {child} improved, though slowly at first.",
        "Friendly and approachable. The practice sheets were very useful.",
    ],
    3: [
        "Knows the subject well, but the pace was a bit fast for my {child}.",
        "Decent classes. Timings changed a few times, which was hard to manage.",
    ],
}
# What a family writes with a request, and what a tutor writes on accepting. None: nothing.
REQUEST_MESSAGES = [
    "My {child} has half-yearly exams in two months. Can we start with the chapters {he} finds hard?",
    "My {child} finds {subject} difficult. Could you start from the basics?",
    "Looking for regular classes and weekly tests before the final exams.",
    "Need help with {subject} homework and revision, three days a week if possible.",
    None,
    None,
]
TEACHER_NOTES = [
    "Please keep the last two test papers ready for the first class.",
    "We will begin with a short test to see where to start.",
    None,
    None,
    None,
]
TIMES = ["7 AM - 8 AM", "4 PM - 5 PM", "5 PM - 6 PM", "6:30 PM - 7:30 PM", "7 PM - 8 PM"]
DAYS = [["mon", "wed", "fri"], ["tue", "thu", "sat"], ["sat", "sun"], ["mon", "thu"]]
