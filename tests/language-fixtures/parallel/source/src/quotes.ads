--  SPDX-License-Identifier: Apache-2.0
--  Character literals of a type named with the word.
package Quotes is

   --  Two letters and the delimiters of Ada text.
   type Parallel is ('A', 'B', '(', ')', ';', '"', ''');

   --  Two values.
   type Pair is array (1 .. 2) of Parallel;

   --  The first letter.
   --  @return The letter.
   function First return Parallel;

   --  The value after another one.
   --  @param Item A value.
   --  @return The next value.
   function Next (Item : Parallel) return Parallel;

   --  The value some steps after another one.
   --  @param Item A value.
   --  @param Steps The number of steps.
   --  @return The later value.
   function Next (Item : Parallel; Steps : Natural) return Parallel;

   --  Whether a value is a delimiter.
   --  @param Item A value.
   --  @return True for a delimiter.
   function Is_Delimiter (Item : Parallel) return Boolean;

   --  The text of a value.
   --  @param Item A value.
   --  @return Its image between quotation marks.
   function Image (Item : Parallel) return String;

   --  Both letters.
   --  @return The letters in order.
   function Both return Pair;

   --  Set a value to the second letter.
   --  @param Item The value.
   procedure Reset (Item : out Parallel);

end Quotes;
