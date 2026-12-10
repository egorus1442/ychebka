# Сборка отчёта.
#   make          — общий отчёт report.pdf (tectonic, XeTeX)
#   make labs     — отдельный PDF на каждую работу: labs/labNN.pdf
#   make pdf-latex — общий отчёт через pdflatex (если установлен TeX Live)
filename = report
LABS = 01 02 03 04 05 06 07 08 09 10 11

pdf:
	tectonic -X compile $(filename).tex

labs:
	mkdir -p labs
	for n in $(LABS); do \
	  sed "s/@N@/$$n/g" lab.tex.in > lab$$n.tex && \
	  tectonic -X compile --outdir labs lab$$n.tex && rm lab$$n.tex; \
	done

pdf-latex:
	pdflatex $(filename).tex && pdflatex $(filename).tex

clean:
	rm -f $(filename).{ps,pdf,log,aux,out,dvi,bbl,blg,toc} lab??.tex
	rm -rf labs

.PHONY: pdf labs pdf-latex clean
