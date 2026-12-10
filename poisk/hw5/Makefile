CXX ?= clang++
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra
HEADERS = skips.hpp ../hw4/bool_index.hpp ../hw3/index.hpp ../hw3/tokenizer.hpp

all: search benchmark

search: search.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ search.cpp

benchmark: benchmark.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ benchmark.cpp

clean:
	rm -f search benchmark

.PHONY: all clean
