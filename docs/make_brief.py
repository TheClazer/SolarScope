"""A short briefing for a teammate who is new to the project:  python docs/make_brief.py
Numbers are read from results/, so run it again after retraining."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtWebEngineCore import QWebEnginePage

from solarscope.server import research

R = research()
M, V, C = R["models"], R["shape"]["rvce"], R["shape"]["connecticut"]
p = lambda x: f"{x * 100:.0f}%"
f = lambda x: f"{x:.2f}"
v1, v2, c1, c2 = V["test_one_stage"], V["test_whole"], C["test_one_stage"], C["test_whole"]
g = R["resolution"]
at = g["gsd"].index(0.8)
table = lambda head, rows, cls="": f"<table class='{cls}'><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join(
    "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"

HTML = f"""<!doctype html><meta charset=utf-8><style>
@page {{ size: A4; margin: 14mm 15mm }} body {{ font: 10pt/1.42 'Segoe UI', sans-serif; color: #0f2233; margin: 0 }}
h1 {{ font-size: 23pt; letter-spacing: -.02em; margin: 0; line-height: 1.1 }} h2 {{ font-size: 13pt; margin: 13px 0 4px; break-after: avoid }} p {{ margin: 0 0 6px }}
.sub {{ color: #5c6f80; margin: 4px 0 10px }} img {{ width: 100%; border-radius: 6px; margin: 4px 0 2px }} small {{ color: #5c6f80; font-size: 8pt }}
table {{ border-collapse: collapse; width: 100%; margin: 4px 0 7px; break-inside: avoid }} th {{ text-align: left; color: #5c6f80; font-weight: 400; font-size: 9pt }} td, th {{ padding: 3.5px 8px 3.5px 0; border-bottom: 1px solid #dfe6eb; vertical-align: top }} td:first-child {{ font-weight: 600; white-space: nowrap }}
ol, ul {{ margin: 2px 0 6px; padding-left: 18px }} li {{ margin-bottom: 3px }} .pitch {{ background: #fff2d6; border-radius: 6px; padding: 9px 13px; font-size: 11pt; margin: 8px 0 }} .q p {{ break-inside: avoid; margin-bottom: 5px }}
</style>
<h1>SolarScope: team briefing</h1>
<p class=sub>Automated Detection of Solar Panel Installations Using High-Resolution Satellite Images<br>
AIML (IS353IA), CY2 group 9. Rayyan Shaikh, Pooja Nagesh, Aiman Suhana. Guide: Prof. Mekhala Vinod Purohit. Code: github.com/TheClazer/SolarScope</p>
<div class=pitch><b>Say this first.</b> Nobody has a complete list of rooftop solar panels. SolarScope finds them in satellite photos, measures them and estimates their power. We wrote the machine learning ourselves in NumPy, and the app can show how each decision was made.</div>
<img src="docs/screenshots/map.png"><small>The app after scanning RVCE. Amber shapes are panels it found. Imagery: Esri, Maxar, Earthstar Geographics.</small>
<h2>Why it matters</h2>
<p>Electricity companies need to know where solar power enters the grid. Cities want to track rooftop solar schemes, and installers want to find roofs without panels. Field surveys are slow, while satellite photos already cover every city.</p>
<h2>How it works</h2>
<ol><li><b>Measure.</b> For every pixel (about 30 cm of ground) we compute 20 attributes: colour, texture, straight lines, and contrast with the surroundings.</li>
<li><b>Vote.</b> A random forest of 30 decision trees votes on whether each pixel is panel. It was trained on photos where the panels were already outlined.</li>
<li><b>Fill.</b> K-means groups pixels of similar colour, so a detection grows to cover the whole panel.</li>
<li><b>Check the shape.</b> A second random forest of 80 trees looks at each shape: size, straightness, tidy rows, contrast with the roof. It rejects most shadows, tanks and roof edges.</li>
<li><b>Complete.</b> A weaker shape is kept if it is within 6 m of a detected panel and has the same colour and direction. Each array then grows to fill its rectangle.</li>
<li><b>Report.</b> Nearby rows are joined into one array. The app gives its area, estimated power and the direction it faces.</li></ol>
<h2>AIML techniques, by syllabus unit</h2>
{table(["Unit", "Technique", "Where we use it"], [
 ["II", "Hill climbing, random restarts, simulated annealing", "Lab demo: search for the best vote threshold. Hill climbing gets stuck on a local maximum; annealing can escape."],
 ["III", "Decision trees, Gini index, entropy", "Every tree in both forests. Each node picks the test that lowers impurity most."],
 ["III", "Overfitting, validation set, model selection", "Lab demo: a deep tree scores 1.00 in training but 0.84 on test pixels. Detector thresholds are chosen on validation photos."],
 ["IV", "Random forest", "The detector itself, twice: once for pixels, once for shapes."],
 ["IV", "Bagging, AdaBoost, KNN, naive Bayes, logistic regression", "Compared with random forest on the same photos."],
 ["V", "K-means, bisecting K-means, SSE, silhouette, purity", "K-means fills in panels. The Lab shows why clustering alone cannot find them."]])}
<h2>Results to remember</h2>
{table(["Question", "Answer"], [
 ["Best of 7 classifiers?", f"Random forest, installation F1 {f(M['Random Forest']['obj_f1'])}. AdaBoost {f(M['AdaBoost']['obj_f1'])}, decision tree {f(M['Decision Tree']['obj_f1'])}, naive Bayes {f(M['Naive Bayes']['obj_f1'])}. Tested on {R['tiles']} unseen Connecticut photos."],
 ["Do the later steps help?", f"On RVCE, correct detections rose from {p(v1['correct'])} to {p(v2['correct'])} and F1 from {f(v1['installation_f1'])} to {f(v2['installation_f1'])}. But arrays found fell from {p(v1['found'])} to {p(v2['found'])}. In Connecticut F1 dipped, {f(c1['installation_f1'])} to {f(c2['installation_f1'])}."],
 ["How sharp must photos be?", f"At 80 cm per pixel, a model trained on 30 cm photos drops to pixel F1 {f(g['reused'][at])}. Retrained for 80 cm it scores {f(g['retrained'][at])}. So train for each satellite."],
 ["Does it work anywhere?", "No. Models trained in one country mostly fail in another, so we trained a separate Bengaluru model."],
 ["Which attributes matter?", "Texture. Without it, pixel F1 falls from " + f(R['clues']['all']) + " to " + f(R['clues']['without']['texture']) + "."]])}
<h2>The demo (about 5 minutes)</h2>
<p>Plan for the 10 minutes: three slides (1:30), this demo (5:15), then questions. Press <b>Present</b>. Next, or Page Down, moves on. The notebook icon shows what to say.</p>
{table(["Step", "What to show", "Time"], [
 ["1. The problem", "RVCE is scanned live: photo, votes, shapes, arrays.", "0:45"],
 ["2. One pixel, 30 trees", "Each cell is one tree; amber voted panel. Below is one tree's path.", "1:00"],
 ["3. Why a second forest", "Red shapes were rejected. Admit that some were real panels.", "0:45"],
 ["4. Training and overfitting", "A tree trains live and overfits. Press Grow 30 trees and the test score rises.", "1:00"],
 ["5. Clustering and search", "K-means finds colours, not panels. Press Climb, then Anneal.", "1:00"],
 ["6. Results and limits", "Compare classifiers, then press Limits.", "0:45"]])}
<p>Extra if there is time: press <b>Years</b> on the map. In 2017 the large RVCE roof is still bare.</p>
<h2>Questions you may get</h2><div class=q>
<p><b>Did you use scikit-learn?</b> No. The algorithms are our own NumPy code in <i>solarscope/ml</i>.</p>
<p><b>Why random forest?</b> Best installation score, trains on a laptop, and every vote can be shown. Many trees on random samples overfit less than one tree.</p>
<p><b>Why not deep learning?</b> It would probably score higher. We used syllabus methods that we can write and explain ourselves.</p>
<p><b>Why F1 and not accuracy?</b> In the Connecticut photos panels cover only about 0.3% of the ground, so a model that never says panel would look accurate. Precision is how many detections are right, recall is how many panels were found, and F1 combines both.</p>
<p><b>How was the data split?</b> By whole photo. Neighbouring pixels are nearly identical, so splitting by pixel would leak answers.</p>
<p><b>Where is the data from?</b> Public labelled sets from the USA, China and Germany, plus Esri photos of Bengaluru.</p></div>
<h2>Be honest about these</h2>
<ul><li>AI drafted the Bengaluru outlines and we have <b>not finished checking them</b>. Do not say the team drew them.</li>
<li>The RVCE score comes from one photo with {v2['n_true']} arrays, which we also looked at during development.</li>
<li>It misses about half the arrays there, such as the small panels on the red roof.</li>
<li>Power is estimated from area (0.2 kW per m²), not measured. Peenya and Electronic City were training areas.</li></ul>
<h2>Words to know</h2>
{table(["Word", "Meaning"], [
 ["Attribute", "One measured number about a pixel or shape, such as brightness. Also called a feature."],
 ["Decision tree", "A chain of yes/no tests on attributes that ends in an answer. Ours are grown top-down, one best test at a time."],
 ["Gini index", "How mixed a group is: 0 means all one class, 0.5 is an even mix of two. A good test lowers it."],
 ["Bagging", "Train each tree on a random sample of the data, then average their votes. A random forest also limits each test to a random few attributes."],
 ["Overfitting", "Memorising the training data: high training score, lower score on new data."],
 ["Validation and test sets", "Validation photos choose the settings. Test photos measure the final score."],
 ["K-means", "Pick K centres, assign each point to the nearest, move the centres, repeat. It needs no labels."],
 ["Hill climbing", "Keep moving to a better neighbour and stop when there is none. It can stop at a local maximum."],
 ["Simulated annealing", "Like hill climbing, but it sometimes accepts a worse step, less often as it cools."],
 ["Installation F1", "F1 counted per solar array. Pixel F1 counts per pixel, so it also judges the outline."]])}
"""

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    page, out = QWebEnginePage(), ROOT / "docs" / "SolarScope_Team_Briefing.pdf"
    tmp = ROOT / "brief_tmp.html"                      # beside docs/ so that the picture path works
    tmp.write_text(HTML, encoding="utf-8")
    layout = QtGui.QPageLayout(QtGui.QPageSize(QtGui.QPageSize.A4), QtGui.QPageLayout.Portrait, QtCore.QMarginsF(15, 13, 15, 13), QtGui.QPageLayout.Millimeter)
    page.loadFinished.connect(lambda ok: page.printToPdf(str(out), layout))
    page.pdfPrintingFinished.connect(lambda path, ok: (print(path, ok), app.quit()))
    page.load(QtCore.QUrl.fromLocalFile(str(tmp)))
    app.exec()
    tmp.unlink()
