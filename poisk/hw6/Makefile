CXX ?= clang++
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra
HEADERS = compress.hpp compressed_index.hpp ../hw4/bool_index.hpp ../hw3/index.hpp ../hw3/tokenizer.hpp ../hw3/qrels.hpp

all: indexer search benchmark evaluate tests

evaluate: evaluate.cpp metrics.hpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ evaluate.cpp

indexer: indexer.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ indexer.cpp

search: search.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ search.cpp

benchmark: benchmark.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ benchmark.cpp

tests: tests.cpp $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ tests.cpp

test: tests
	./tests

clean:
	rm -f indexer search benchmark evaluate tests

.PHONY: all clean test
