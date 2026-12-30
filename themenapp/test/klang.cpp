#include <cstdio>
#include "../quelle/Klang.hpp"

int main(int argc, char** argv)
{
	if (argc != 5)
		return 2;
	const bool ok = KlangEinbauen(argv[1], argv[2], argv[3], argv[4]);
	std::puts(ok ? "eingebaut" : "nichts eingebaut");
	return ok ? 0 : 1;
}
