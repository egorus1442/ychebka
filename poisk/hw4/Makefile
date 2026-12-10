CXX ?= clang++
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra
HEADERS = bool_index.hpp ../hw3/index.hpp ../hw3/tokenizer.hpp

all: indexer search tests

indexer: indexer.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ indexer.cpp

search: search.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ search.cpp

tests: tests.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ tests.cpp

test: tests
	./tests

clean:
	rm -f indexer search tests

.PHONY: all clean test
