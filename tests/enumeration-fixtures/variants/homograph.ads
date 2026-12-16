--  SPDX-License-Identifier: Apache-2.0
--  Synthetic GNATDOC-PUBLICATION-002 fixture: enumerations whose abbreviation
--  by GNATdoc 26.0.0 is valid, or is valid except for lone comma lines.
package Enumerations is

   --  Ten literals are never abbreviated.
   type Ten is (
      --  Literal 1.
      Alpha,
      --  Literal 2.
      Bravo,
      --  Literal 3.
      Charlie,
      --  Literal 4.
      Dingo,
      --  Literal 5.
      Echo,
      --  Literal 6.
      Foxtrot,
      --  Literal 7.
      Golf,
      --  Literal 8.
      Hotel,
      --  Literal 9.
      India,
      --  Literal 10.
      Juliett);

   --  Eleven literals: one deleted literal.
   type Eleven is (
      --  Literal 1.
      Alpha,
      --  Literal 2.
      Bravo,
      --  Literal 3.
      Charlie,
      --  Literal 4.
      Dingo,
      --  Literal 5.
      Echo,
      --  Literal 6.
      Foxtrot,
      --  Literal 7.
      Golf,
      --  Literal 8.
      Hotel,
      --  Literal 9.
      India,
      --  Literal 10.
      Juliett,
      --  Literal 11.
      Kilo);

   --  Thirteen literals.
   type Thirteen is (
      --  Literal 1.
      Alpha,
      --  Literal 2.
      Bravo,
      --  Literal 3.
      Charlie,
      --  Literal 4.
      Dingo,
      --  Literal 5.
      Echo,
      --  Literal 6.
      Foxtrot,
      --  Literal 7.
      Golf,
      --  Literal 8.
      Hotel,
      --  Literal 9.
      India,
      --  Literal 10.
      Juliett,
      --  Literal 11.
      Kilo,
      --  Literal 12.
      Lima,
      --  Literal 13.
      Mike);

   --  The literals of Thirteen under another name.
   type Twin is (
      --  Literal 1.
      Alpha,
      --  Literal 2.
      Bravo,
      --  Literal 3.
      Charlie,
      --  Literal 4.
      Dingo,
      --  Literal 5.
      Echo,
      --  Literal 6.
      Foxtrot,
      --  Literal 7.
      Golf,
      --  Literal 8.
      Hotel,
      --  Literal 9.
      India,
      --  Literal 10.
      Juliett,
      --  Literal 11.
      Kilo,
      --  Literal 12.
      Lima,
      --  Literal 13.
      Mike);

   --  Seventeen literals.
   type Seventeen is (
      --  Literal 1.
      Alpha,
      --  Literal 2.
      Bravo,
      --  Literal 3.
      Charlie,
      --  Literal 4.
      Dingo,
      --  Literal 5.
      Echo,
      --  Literal 6.
      Foxtrot,
      --  Literal 7.
      Golf,
      --  Literal 8.
      Hotel,
      --  Literal 9.
      India,
      --  Literal 10.
      Juliett,
      --  Literal 11.
      Kilo,
      --  Literal 12.
      Lima,
      --  Literal 13.
      Mike,
      --  Literal 14.
      November,
      --  Literal 15.
      Oscar,
      --  Literal 16.
      Papa,
      --  Literal 17.
      Quebec);

   --  Twenty literals.
   type Twenty is (
      --  Literal 1.
      Alpha,
      --  Literal 2.
      Bravo,
      --  Literal 3.
      Charlie,
      --  Literal 4.
      Dingo,
      --  Literal 5.
      Echo,
      --  Literal 6.
      Foxtrot,
      --  Literal 7.
      Golf,
      --  Literal 8.
      Hotel,
      --  Literal 9.
      India,
      --  Literal 10.
      Juliett,
      --  Literal 11.
      Kilo,
      --  Literal 12.
      Lima,
      --  Literal 13.
      Mike,
      --  Literal 14.
      November,
      --  Literal 15.
      Oscar,
      --  Literal 16.
      Papa,
      --  Literal 17.
      Quebec,
      --  Literal 18.
      Romeo,
      --  Literal 19.
      Sierra,
      --  Literal 20.
      Tango);

   --  No comments: valid abbreviation.
   type Plain is (
      Alpha,
      Bravo,
      Charlie,
      Dingo,
      Echo,
      Foxtrot,
      Golf,
      Hotel,
      India,
      Juliett,
      Kilo,
      Lima,
      Mike);

   --  Trailing comments: valid abbreviation.
   type Trailing is (
      Alpha,  --  Literal 1.
      Bravo,  --  Literal 2.
      Charlie,  --  Literal 3.
      Dingo,  --  Literal 4.
      Echo,  --  Literal 5.
      Foxtrot,  --  Literal 6.
      Golf,  --  Literal 7.
      Hotel,  --  Literal 8.
      India,  --  Literal 9.
      Juliett,  --  Literal 10.
      Kilo,  --  Literal 11.
      Lima,  --  Literal 12.
      Mike);  --  Literal 13.

   --  Comments above rendered literals only: valid abbreviation.
   type Rendered_Only is (
      --  Literal 1.
      Alpha,
      --  Literal 2.
      Bravo,
      --  Literal 3.
      Charlie,
      --  Literal 4.
      Dingo,
      --  Literal 5.
      Echo,
      --  Literal 6.
      Foxtrot,
      --  Literal 7.
      Golf,
      --  Literal 8.
      Hotel,
      India,
      Juliett,
      Kilo,
      --  Literal 12.
      Lima,
      --  Literal 13.
      Mike);

   --  One of three deleted literals has a comment above it.
   type Mixed is (
      Alpha,
      Bravo,
      --  Literal 3.
      Charlie,
      Dingo,
      Echo,
      Foxtrot,
      Golf,
      Hotel,
      India,
      --  Literal 10.
      Juliett,
      Kilo,
      Lima,
      --  Literal 13.
      Mike);

   --  Longer comments and comments on both sides.
   type Both_Sides is (
      --  Literal 1,
      --  second line.
      Alpha,  --  Tail.
      --  Literal 2,
      --  second line.
      Bravo,  --  Tail.
      --  Literal 3,
      --  second line.
      Charlie,  --  Tail.
      --  Literal 4,
      --  second line.
      Dingo,  --  Tail.
      --  Literal 5,
      --  second line.
      Echo,  --  Tail.
      --  Literal 6,
      --  second line.
      Foxtrot,  --  Tail.
      --  Literal 7,
      --  second line.
      Golf,  --  Tail.
      --  Literal 8,
      --  second line.
      Hotel,  --  Tail.
      --  Literal 9,
      --  second line.
      India,  --  Tail.
      --  Literal 10,
      --  second line.
      Juliett,  --  Tail.
      --  Literal 11,
      --  second line.
      Kilo,  --  Tail.
      --  Literal 12,
      --  second line.
      Lima,  --  Tail.
      --  Literal 13,
      --  second line.
      Mike);  --  Tail.

   --  Blank lines have the effect of comment lines.
   type Blank_Lines is (

      Alpha,

      Bravo,

      Charlie,

      Dingo,

      Echo,

      Foxtrot,

      Golf,

      Hotel,

      India,

      Juliett,

      Kilo,

      Lima,

      Mike);

   --  Two literals on a line: one comma for every second deleted literal.
   type Paired is (
      --  Literals 1 and 2.
      Alpha, Bravo,
      --  Literals 3 and 4.
      Charlie, Dingo,
      --  Literals 5 and 6.
      Echo, Foxtrot,
      --  Literals 7 and 8.
      Golf, Hotel,
      --  Literals 9 and 10.
      India, Juliett,
      --  Literals 11 and 12.
      Kilo, Lima,
      --  Literals 13 and 14.
      Mike, November,
      --  Literals 15 and 16.
      Oscar, Papa);

   --  Character and identifier literals.
   type Symbols is (
      --  Literal 1.
      'a',
      --  Literal 2.
      'A',
      --  Literal 3.
      ',',
      --  Literal 4.
      '(',
      --  Literal 5.
      ')',
      --  Literal 6.
      ';',
      --  Literal 7.
      '-',
      --  Literal 8.
      ''',
      --  Literal 9.
      '"',
      --  Literal 10.
      Comma,
      --  Literal 11.
      ' ',
      --  Literal 12.
      '.',
      --  Literal 13.
      'z');

   type Thirteen is (
      --  Literal 1.
      Alpha,
      --  Literal 2.
      Bravo,
      --  Literal 3.
      Charlie,
      --  Literal 4.
      Dingo,
      --  Literal 5.
      Echo,
      --  Literal 6.
      Foxtrot,
      --  Literal 7.
      Golf,
      --  Literal 8.
      Hotel,
      --  Literal 9.
      India,
      --  Literal 10.
      Juliett,
      --  Literal 11.
      Kilo,
      --  Literal 12.
      Lima,
      --  Literal 13.
      Mike);

   --  Indexed by an abbreviated type.
   type Thirteen_Set is array (Thirteen) of Boolean;

   --  Type links to two abbreviated declarations.
   function Next (Item : Thirteen) return Seventeen;

end Enumerations;
