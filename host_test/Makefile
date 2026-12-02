CXX ?= g++
OUT ?= $(or $(TMPDIR),/tmp)/cubespace_host_test
TESTS := $(basename $(notdir $(wildcard test_*.cpp)))

.PHONY: all
all:
	@mkdir -p $(OUT)
	@set -e; for t in $(TESTS); do \
	  $(CXX) -std=c++17 -I ../libraries/CubeSpaceProto -I ../cube_fw $$t.cpp -o $(OUT)/$$t; \
	  $(OUT)/$$t; \
	done
