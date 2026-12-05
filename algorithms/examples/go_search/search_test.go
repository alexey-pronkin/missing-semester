package search

import (
	"fmt"
	"math"
	"math/rand"
	"slices"
	"sort"
	"testing"
)

func TestSearch(t *testing.T) {
	tests := []struct {
		name   string
		nums   []int
		target int
		want   int
	}{
		{"leetcode found", []int{-1, 0, 3, 5, 9, 12}, 9, 4},
		{"leetcode missing", []int{-1, 0, 3, 5, 9, 12}, 2, -1},
		{"empty", nil, 1, -1},
		{"single hit", []int{5}, 5, 0},
		{"single miss", []int{5}, 4, -1},
		{"first", []int{1, 2, 3}, 1, 0},
		{"last", []int{1, 2, 3}, 3, 2},
		{"below all", []int{1, 2, 3}, 0, -1},
		{"above all", []int{1, 2, 3}, 4, -1},
		{"extremes", []int{math.MinInt, 0, math.MaxInt}, math.MaxInt, 2},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			if got := Search(tc.nums, tc.target); got != tc.want {
				t.Fatalf("Search(%v, %d) = %d, want %d", tc.nums, tc.target, got, tc.want)
			}
		})
	}
}

func TestBounds(t *testing.T) {
	nums := []int{1, 2, 2, 2, 5, 7}
	tests := []struct {
		target, lower, upper int
	}{
		{0, 0, 0},
		{1, 0, 1},
		{2, 1, 4},
		{3, 4, 4},
		{5, 4, 5},
		{7, 5, 6},
		{8, 6, 6},
	}
	for _, tc := range tests {
		t.Run(fmt.Sprint(tc.target), func(t *testing.T) {
			if got := LowerBound(nums, tc.target); got != tc.lower {
				t.Errorf("LowerBound = %d, want %d", got, tc.lower)
			}
			if got := UpperBound(nums, tc.target); got != tc.upper {
				t.Errorf("UpperBound = %d, want %d", got, tc.upper)
			}
		})
	}
	if LowerBound(nil, 1) != 0 || UpperBound(nil, 1) != 0 {
		t.Error("пустой срез: ожидали 0")
	}
}

// Сравнение со стандартной библиотекой и линейным поиском на случайных данных.
func TestPropertyVsStdlib(t *testing.T) {
	rng := rand.New(rand.NewSource(1))
	for iter := 0; iter < 2000; iter++ {
		n := rng.Intn(30)
		nums := make([]int, n)
		for i := range nums {
			nums[i] = rng.Intn(20) - 10
		}
		slices.Sort(nums)
		target := rng.Intn(24) - 12

		lower := LowerBound(nums, target)
		if want := sort.SearchInts(nums, target); lower != want {
			t.Fatalf("LowerBound(%v, %d) = %d, sort.SearchInts = %d", nums, target, lower, want)
		}
		stdIdx, found := slices.BinarySearch(nums, target)
		if lower != stdIdx {
			t.Fatalf("LowerBound(%v, %d) = %d, slices.BinarySearch = %d", nums, target, lower, stdIdx)
		}
		upper := UpperBound(nums, target)
		if want := sort.Search(n, func(i int) bool { return nums[i] > target }); upper != want {
			t.Fatalf("UpperBound(%v, %d) = %d, want %d", nums, target, upper, want)
		}
		count := 0
		for _, x := range nums {
			if x == target {
				count++
			}
		}
		if upper-lower != count {
			t.Fatalf("upper-lower = %d, count = %d", upper-lower, count)
		}

		idx := Search(nums, target)
		if found != (idx != -1) || found != (Linear(nums, target) != -1) {
			t.Fatalf("Search(%v, %d) = %d, found = %v", nums, target, idx, found)
		}
		if idx != -1 && nums[idx] != target {
			t.Fatalf("Search(%v, %d) = %d указывает на %d", nums, target, idx, nums[idx])
		}
	}
}

func TestMidOverflow(t *testing.T) {
	lo, hi := math.MaxInt-10, math.MaxInt-2
	if got := MidNaive(lo, hi); got >= 0 {
		t.Fatalf("ожидали переполнение (lo+hi)/2, получили %d", got)
	}
	want := math.MaxInt - 6
	if got := MidSafe(lo, hi); got != want {
		t.Fatalf("MidSafe = %d, want %d", got, want)
	}
	if got := MidUnsigned(lo, hi); got != want {
		t.Fatalf("MidUnsigned = %d, want %d", got, want)
	}
}

var sink int

func benchData(n int) ([]int, []int) {
	rng := rand.New(rand.NewSource(42))
	nums := make([]int, n)
	for i := range nums {
		nums[i] = 2 * i // чётные: половина запросов промахивается
	}
	queries := make([]int, 1024)
	for i := range queries {
		queries[i] = rng.Intn(2 * n)
	}
	return nums, queries
}

func BenchmarkSearch(b *testing.B) {
	impls := []struct {
		name string
		fn   func([]int, int) int
	}{
		{"Linear", Linear},
		{"Search", Search},
		{"LowerBound", LowerBound},
		{"sort.SearchInts", sort.SearchInts},
		{"sort.Search", func(nums []int, x int) int {
			return sort.Search(len(nums), func(i int) bool { return nums[i] >= x })
		}},
		{"slices.BinarySearch", func(nums []int, x int) int {
			i, _ := slices.BinarySearch(nums, x)
			return i
		}},
	}
	for _, n := range []int{8, 64, 1 << 10, 1 << 20} {
		nums, queries := benchData(n)
		for _, impl := range impls {
			if impl.name == "Linear" && n > 1<<10 {
				continue
			}
			b.Run(fmt.Sprintf("%s/n=%d", impl.name, n), func(b *testing.B) {
				s := 0
				for i := 0; i < b.N; i++ {
					s += impl.fn(nums, queries[i&1023])
				}
				sink = s
			})
		}
	}
}
