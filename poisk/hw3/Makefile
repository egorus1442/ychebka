CXX ?= clang++
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra

all: search experiments tests

search: search.cpp index.hpp tokenizer.hpp
	$(CXX) $(CXXFLAGS) -o $@ search.cpp

experiments: experiments.cpp index.hpp tokenizer.hpp qrels.hpp
	$(CXX) $(CXXFLAGS) -o $@ experiments.cpp

tests: tests.cpp index.hpp tokenizer.hpp
	$(CXX) $(CXXFLAGS) -o $@ tests.cpp

test: tests
	./tests

clean:
	rm -f search experiments tests

.PHONY: all clean test
