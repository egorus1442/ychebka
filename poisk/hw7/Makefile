CXX ?= clang++
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra
HEADERS = ../hw3/index.hpp ../hw3/tokenizer.hpp ../hw3/qrels.hpp ../hw4/bool_index.hpp ../hw6/metrics.hpp

all: search evaluate tests

search: search.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ search.cpp

evaluate: evaluate.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ evaluate.cpp

tests: tests.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ tests.cpp

test: tests
	./tests

clean:
	rm -f search evaluate tests

.PHONY: all clean test
